using System.Collections.Generic;

public sealed class Global
{
    public static Global Instance;
    public KMod.Manager modManager;
}

// Only for isolated upstream loader tests; no game UI/native runtime is invoked.
public static class WorkshopTestSeams
{
    public static string FormatAsLink(string text, string key) { return text; }
    public static int StringHash(string text) { return text == null ? 0 : text.GetHashCode(); }
}

namespace CustomizeGeyserPortable
{
    internal static class WorkshopLocalization
    {
        internal static string Text(string chinese, string english) { return english; }
    }
}

namespace KMod
{
    public sealed class Manager { public List<Mod> mods = new List<Mod>(); }
    public sealed class Label { public string id; }
    public sealed class Mod
    {
        public Label label = new Label();
        public string staticID;
        public string ContentPath;
        public bool ActiveDlcEnabled;
        public bool IsEnabledForActiveDlc() { return ActiveDlcEnabled; }
    }
}

namespace UnityEngine
{
    public static class Debug
    {
        public static readonly List<string> Messages = new List<string>();
        public static void Log(object value) { Messages.Add(value.ToString()); }
    }
}
