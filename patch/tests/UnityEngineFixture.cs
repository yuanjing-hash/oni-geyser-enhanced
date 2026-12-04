// A small test double for Unity's managed-wrapper lifetime semantics.
// No game code or engine assets are included in this fixture.
using System;
using System.Collections.Generic;
using System.Reflection;
[assembly: AssemblyVersion("0.0.0.0")]
namespace UnityEngine
{
    public class Object
    {
        public bool Alive = true;
        public static implicit operator bool(Object value)
        {
            return !ReferenceEquals(value, null) && value.Alive;
        }
    }

    public class Transform : Object
    {
        public int Index;
        public int GetSiblingIndex() { return Index; }
        public void SetSiblingIndex(int value) { Index = value; }
    }

    public class GameObject : Object
    {
        public readonly Transform StoredTransform = new Transform();
        public readonly Dictionary<string, GameObject> Children = new Dictionary<string, GameObject>();
        public Transform transform
        {
            get
            {
                if (!this) throw new NullReferenceException("Destroyed native object retains a managed wrapper.");
                return StoredTransform;
            }
        }
        public GameObject FindChild(string name)
        {
            if (!this) throw new NullReferenceException("Root was destroyed.");
            GameObject child;
            return Children.TryGetValue(name, out child) && child ? child : null;
        }
    }

    public static class Debug
    {
        public static readonly List<string> Messages = new List<string>();
        public static void Log(object value) { Messages.Add(value.ToString()); }
        public static void LogWarning(object value) { Messages.Add(value.ToString()); }
    }
}
