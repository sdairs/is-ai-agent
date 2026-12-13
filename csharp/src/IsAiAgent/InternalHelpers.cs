#nullable enable

using System;

namespace IsAiAgent
{
    internal readonly struct ParsedTraceparent
    {
        public ParsedTraceparent(string traceId, string parentId, byte flags)
        {
            TraceId = traceId;
            ParentId = parentId;
            Flags = flags;
        }

        public string TraceId { get; }
        public string ParentId { get; }
        public byte Flags { get; }
    }

    internal static class InternalHelpers
    {
        public static string ToAsciiLower(string value)
        {
            bool hasUpper = false;
            for (int i = 0; i < value.Length; i++)
            {
                char c = value[i];
                if (c >= 'A' && c <= 'Z')
                {
                    hasUpper = true;
                    break;
                }
            }

            if (!hasUpper)
            {
                return value;
            }

            char[] chars = value.ToCharArray();
            for (int i = 0; i < chars.Length; i++)
            {
                char c = chars[i];
                if (c >= 'A' && c <= 'Z')
                {
                    chars[i] = (char)(c + 32);
                }
            }

            return new string(chars);
        }

        public static bool EqualsAsciiIgnoreCase(string a, string b)
        {
            if (a.Length != b.Length)
            {
                return false;
            }

            for (int i = 0; i < a.Length; i++)
            {
                char ca = a[i];
                char cb = b[i];
                if (ca == cb)
                {
                    continue;
                }

                if (ca >= 'A' && ca <= 'Z')
                {
                    ca = (char)(ca + 32);
                }

                if (cb >= 'A' && cb <= 'Z')
                {
                    cb = (char)(cb + 32);
                }

                if (ca != cb)
                {
                    return false;
                }
            }

            return true;
        }

        public static string? Nonblank(string? value)
        {
            return value is not null && value.Trim().Length > 0 ? value : null;
        }

        public static bool IsFalsy(string value)
        {
            string trimmed = value.Trim();
            string[] falsy = GeneratedRules.FalsyValues;
            for (int i = 0; i < falsy.Length; i++)
            {
                if (EqualsAsciiIgnoreCase(trimmed, falsy[i]))
                {
                    return true;
                }
            }

            return false;
        }

        public static bool IsTruthy(string value)
        {
            string trimmed = value.Trim();
            string[] truthy = GeneratedRules.TruthyValues;
            for (int i = 0; i < truthy.Length; i++)
            {
                if (EqualsAsciiIgnoreCase(trimmed, truthy[i]))
                {
                    return true;
                }
            }

            return false;
        }

        public static string? GenericValue(string? value)
        {
            string? nb = Nonblank(value);
            return nb is not null && !IsFalsy(nb) ? nb : null;
        }

        /// <summary>
        /// Classifies a generic <c>AI_AGENT</c> / <c>AGENT</c> value in 3 stages:
        /// 1. Whole trimmed value (preserving vendor names containing underscores).
        /// 2. Prefix before <c>@</c> (<c>name@version</c>).
        /// 3. Prefix before <c>_&lt;digit&gt;...</c> (<c>name_version_surface</c>).
        /// </summary>
        public static AgentId ClassifyGenericValue(string value)
        {
            string trimmed = value.Trim();
            AgentId whole = GeneratedRules.ClassifyAgentValue(trimmed);
            if (whole.IsKnown())
            {
                return whole;
            }

            string baseStr;
            int atIndex = trimmed.IndexOf('@');
            if (atIndex >= 0)
            {
                string head = trimmed.Substring(0, atIndex);
                AgentId byAt = GeneratedRules.ClassifyAgentValue(head);
                if (byAt.IsKnown())
                {
                    return byAt;
                }

                baseStr = head;
            }
            else
            {
                baseStr = trimmed;
            }

            int underscoreIndex = baseStr.IndexOf('_');
            if (underscoreIndex >= 0 && underscoreIndex + 1 < baseStr.Length)
            {
                char next = baseStr[underscoreIndex + 1];
                if (next >= '0' && next <= '9')
                {
                    return GeneratedRules.ClassifyAgentValue(baseStr.Substring(0, underscoreIndex));
                }
            }

            return AgentId.Unknown;
        }

        public static bool TryParseTraceparent(string raw, out ParsedTraceparent parsed)
        {
            // W3C Trace Context: version "-" trace-id "-" parent-id "-" trace-flags
            // (future versions != "00" may append additional "-" delimited fields).
            string[] parts = raw.Split('-');
            if (parts.Length < 4)
            {
                parsed = default;
                return false;
            }

            string version = parts[0];
            string traceId = parts[1];
            string parentId = parts[2];
            string flagsStr = parts[3];

            if (string.Equals(version, "00", StringComparison.Ordinal) && parts.Length > 4)
            {
                parsed = default;
                return false;
            }

            bool valid = IsLowerHex(version, 2)
                && !string.Equals(version, "ff", StringComparison.Ordinal)
                && IsLowerHex(traceId, 32)
                && HasNonZero(traceId)
                && IsLowerHex(parentId, 16)
                && HasNonZero(parentId)
                && IsLowerHex(flagsStr, 2);

            if (!valid)
            {
                parsed = default;
                return false;
            }

            byte flags = (byte)((HexNibble(flagsStr[0]) << 4) | HexNibble(flagsStr[1]));
            parsed = new ParsedTraceparent(traceId, parentId, flags);
            return true;
        }

        private static bool IsLowerHex(string value, int expectedLength)
        {
            if (value.Length != expectedLength)
            {
                return false;
            }

            for (int i = 0; i < value.Length; i++)
            {
                char c = value[i];
                if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f')))
                {
                    return false;
                }
            }

            return true;
        }

        private static bool HasNonZero(string value)
        {
            for (int i = 0; i < value.Length; i++)
            {
                if (value[i] != '0')
                {
                    return true;
                }
            }

            return false;
        }

        private static int HexNibble(char c) =>
            c >= '0' && c <= '9' ? c - '0' : (c - 'a') + 10;
    }
}
