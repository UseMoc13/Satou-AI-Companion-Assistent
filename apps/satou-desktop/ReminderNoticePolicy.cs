using System;

namespace Satou.Desktop;

internal static class ReminderNoticePolicy
{
    internal static bool IsQuiet(TimeOnly now, TimeOnly start, TimeOnly end) =>
        start < end ? now >= start && now < end :
        start > end && (now >= start || now < end);
}
