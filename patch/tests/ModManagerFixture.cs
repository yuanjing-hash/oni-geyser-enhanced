// Minimal owner shape and unsafe sort behavior, used to exercise the real
// compiled compatibility DLL with real Harmony but no running game.
using System;
using System.Runtime.CompilerServices;
using UnityEngine;
namespace Ony.OxygenNotIncluded.ModManager
{
    public class ButtonInfo
    {
        public GameObject Backing;
        public bool ThrowOnAccess;
        public GameObject GameObject
        {
            get
            {
                if (ThrowOnAccess) throw new InvalidOperationException("Unrelated getter failure.");
                return Backing;
            }
        }
    }
    public class ModVisualBuilder
    {
#if MISSING_ROOT_FIELD
        public GameObject RootContainer { get; set; }
#else
        public GameObject RootContainer;
#endif
        public ButtonInfo UpdateButton { get; set; }
        public int SortCalls;
#if BAD_SIGNATURE
        [MethodImpl(MethodImplOptions.NoInlining)]
        private int SortButtons() { SortCalls++; return 7; }
#else
        [MethodImpl(MethodImplOptions.NoInlining)]
        private void SortButtons()
        {
            int index = UpdateButton.GameObject.transform.GetSiblingIndex() - 1;
            foreach (string name in new[] { "patreon-logo", "github-logo", "discord-logo", "DiscordLogo" })
            {
                GameObject logo = RootContainer.FindChild(name);
                if (!ReferenceEquals(logo, null)) logo.transform.SetSiblingIndex(index);
            }
            SortCalls++;
        }
#endif
        [MethodImpl(MethodImplOptions.NoInlining)]
        public void InvokeSort() { SortButtons(); }
    }
}
