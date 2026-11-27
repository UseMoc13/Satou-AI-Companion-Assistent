using System;
using System.Collections.Generic;
using System.Text.Json;

namespace Satou.Desktop;

// G19.2.4: One malformed DISPLAY packet must never tear down the voice
// listener and implicitly close the avatar. JSON is never logged.
internal static class VisualVoicePacketGuard
{
    internal static bool TryParse(string? line, out JsonDocument? packet)
    {
        packet = null;
        if (line == null || line.Length == 0 || line.Length > 48_000)
            return false;
        try
        {
            var parsed = JsonDocument.Parse(line,
                new JsonDocumentOptions { MaxDepth = 32 });
            if (parsed.RootElement.ValueKind != JsonValueKind.Object)
            {
                parsed.Dispose();
                return false;
            }
            packet = parsed;
            return true;
        }
        catch (JsonException)
        {
            return false;
        }
    }

    // Data-validation errors are per-packet, not a reason to stop reading
    // the next newline. Stream/transport failures are handled separately.
    internal static bool IsRecoverablePacketError(Exception error) =>
        error is JsonException or KeyNotFoundException or
                 InvalidOperationException or FormatException or OverflowException;
}
