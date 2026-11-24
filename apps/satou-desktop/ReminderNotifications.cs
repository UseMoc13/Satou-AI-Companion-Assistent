using System;
using System.Drawing;
using System.Globalization;
using System.Text.Json;
using System.Threading;
using System.Windows.Forms;

namespace Satou.Desktop;

// Poll only while the interactive desktop can display a notice.
internal sealed class ReminderNotifications : IDisposable
{
    private readonly System.Windows.Forms.Timer timer = new() { Interval = 1000 };
    private readonly Mutex ownership = new(false, @"Local\SatouReminderNotifications");
    private readonly Func<object, string?> send;
    private readonly Func<bool> available;
    private readonly Func<Rectangle> avatarBounds;
    private readonly Func<string, string, int, bool> act;
    private readonly TimeOnly quietStart;
    private readonly TimeOnly quietEnd;

    private bool ownsMutex;
    private string? pending;
    private long sentAt;
    private long nextPoll;
    private string? shownTicket;
    private Notice? notice;

    private ReminderNotifications(Func<object, string?> send, Func<bool> available,
        Func<Rectangle> avatarBounds, Func<string, string, int, bool> act,
        TimeOnly quietStart, TimeOnly quietEnd)
    {
        this.send = send;
        this.available = available;
        this.avatarBounds = avatarBounds;
        this.act = act;
        this.quietStart = quietStart;
        this.quietEnd = quietEnd;
        timer.Tick += (_, _) => Tick();
        timer.Start();
    }

    internal static ReminderNotifications? Start(Func<object, string?> send,
        Func<bool> available, Func<Rectangle> avatarBounds, Func<string, string, int, bool> act)
    {
        if (Environment.GetEnvironmentVariable("SATOU_REMINDER_NOTIFICATIONS") != "1") return null;
        var hours = Environment.GetEnvironmentVariable("SATOU_REMINDER_QUIET_HOURS") ?? "22:00-07:00";
        var parts = hours.Split('-');
        if (parts.Length != 2 ||
            !TimeOnly.TryParseExact(parts[0], "HH:mm", CultureInfo.InvariantCulture,
                                    DateTimeStyles.None, out var start) ||
            !TimeOnly.TryParseExact(parts[1], "HH:mm", CultureInfo.InvariantCulture,
                                    DateTimeStyles.None, out var end))
            return null;
        return new ReminderNotifications(send, available, avatarBounds, act, start, end);
    }

    private bool CanShow() => available() &&
        !ReminderNoticePolicy.IsQuiet(TimeOnly.FromDateTime(DateTime.Now), quietStart, quietEnd) &&
        !CompanionWindowSurfaces.ForegroundIsFullscreen();

    private void Tick()
    {
        if (!ownsMutex)
        {
            try { ownsMutex = ownership.WaitOne(0); }
            catch (AbandonedMutexException) { ownsMutex = true; }
            if (!ownsMutex) return;
        }
        long now = Environment.TickCount64;
        if (notice is not null)
        {
            bool show = CanShow();
            if (show && !notice.Visible) notice.Show();
            else if (!show && notice.Visible) notice.Hide();
        }
        if (pending is not null && now - sentAt < 10000) return;
        pending = null;
        if (shownTicket is not null)
            Send(new { action = "notification.shown", ticket = shownTicket });
        else if (notice is null && now >= nextPoll && CanShow())
        {
            nextPoll = now + 5000;
            Send(new { action = "notification.poll" });
        }
    }

    private void Send(object payload)
    {
        pending = send(payload);
        sentAt = Environment.TickCount64;
    }

    internal bool ApplyResult(string ident, JsonElement response)
    {
        if (pending != ident) return false;
        pending = null;
        if (!response.TryGetProperty("data", out var data) || data.ValueKind != JsonValueKind.Object)
        {
            // A stale delivery must not expose actions for the wrong revision.
            if (shownTicket is not null)
            {
                shownTicket = null;
                notice?.Close();
            }
            return true;
        }
        if (!data.TryGetProperty("ticket", out var token)) return true;
        string? ticket = token.GetString();
        if (ticket is null) return true;
        int revision = data.GetProperty("revision").GetInt32();
        if (shownTicket == ticket)
        {
            shownTicket = null;
            notice?.EnableActions(revision);
            return true;
        }
        if (!CanShow() || notice is not null) return true;
        string id = data.GetProperty("id").GetString() ?? "";
        string title = data.GetProperty("title").GetString() ?? "";
        string message = data.GetProperty("message").GetString() ?? "";
        var next = new Notice(title, message, avatarBounds(), (action, version) => act(action, id, version));
        next.FormClosed += (_, _) => { if (notice == next) notice = null; };
        notice = next;
        next.Show();
        next.Update();
        if (next.Visible)
        {
            shownTicket = ticket;
            Send(new { action = "notification.shown", ticket });
        }
        return true;
    }

    public void Dispose()
    {
        timer.Stop();
        timer.Dispose();
        notice?.Close();
        if (ownsMutex) ownership.ReleaseMutex();
        ownership.Dispose();
    }

    private sealed class Notice : Form
    {
        private readonly FlowLayoutPanel controls = new() { Dock = DockStyle.Bottom, Height = 40 };
        private int revision;
        protected override bool ShowWithoutActivation => true;

        internal Notice(string title, string message, Rectangle avatar, Func<string, int, bool> act)
        {
            Text = "Pengingat Satou";
            ClientSize = new Size(320, 160);
            FormBorderStyle = FormBorderStyle.FixedToolWindow;
            ShowInTaskbar = false;
            TopMost = true;
            StartPosition = FormStartPosition.Manual;
            var area = Screen.FromRectangle(avatar).WorkingArea;
            Location = new Point(Math.Clamp(avatar.Right - Width, area.Left, Math.Max(area.Left, area.Right - Width)),
                                 Math.Clamp(avatar.Top - Height - 8, area.Top, Math.Max(area.Top, area.Bottom - Height)));
            var text = new TextBox { Dock = DockStyle.Fill, ReadOnly = true, Multiline = true,
                                     ScrollBars = ScrollBars.Vertical, Text = title + "\r\n\r\n" + message };
            Controls.Add(text);
            Controls.Add(controls);
            Add("Buka", "open");
            Add("Tunda 10 mnt", "snooze");
            Add("Abaikan", "dismiss");
            controls.Enabled = false;

            void Add(string label, string action)
            {
                var button = new Button { AutoSize = true, Text = label };
                button.Click += (_, _) => { if (act(action, revision)) Close(); };
                controls.Controls.Add(button);
            }
        }

        internal void EnableActions(int version)
        {
            revision = version;
            controls.Enabled = true;
        }
    }
}
