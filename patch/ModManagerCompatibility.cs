using System;
using System.Reflection;
using HarmonyLib;
using UnityEngine;

namespace CustomizeGeyserPortable
{
    /// <summary>
    /// Mod Manager schedules SortButtons on Global, which can outlive its menu.
    /// Only skip that callback when its owning UI has already been disposed.
    /// </summary>
    public static class ModManagerCompatibility
    {
        private const string BuilderName = "Ony.OxygenNotIncluded.ModManager.ModVisualBuilder";
        private const string ButtonName = "Ony.OxygenNotIncluded.ModManager.ButtonInfo";
        private const BindingFlags InstanceMembers = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
        private static bool installed;
        private static bool unsupportedReported;
        private static bool staleReported;
        private static FieldInfo rootField;
        private static MethodInfo updateGetter;
        private static MethodInfo gameObjectGetter;

        // Called after every mod assembly has loaded, independent of load order.
        public static void Install(Harmony harmony)
        {
            if (installed) return;
            Type builder = null;
            foreach (Assembly assembly in AppDomain.CurrentDomain.GetAssemblies())
            {
                builder = assembly.GetType(BuilderName, false);
                if (builder != null) break;
            }
            if (builder == null) return; // Mod Manager is an optional dependency.

            MethodInfo sort = builder.GetMethod("SortButtons", InstanceMembers, null, Type.EmptyTypes, null);
            FieldInfo root = builder.GetField("RootContainer", InstanceMembers);
            PropertyInfo update = builder.GetProperty("UpdateButton", InstanceMembers);
            MethodInfo getUpdate = update == null ? null : update.GetGetMethod(true);
            Type buttonType = update == null ? null : update.PropertyType;
            PropertyInfo gameObject = buttonType == null ? null : buttonType.GetProperty("GameObject", InstanceMembers);
            MethodInfo getGameObject = gameObject == null ? null : gameObject.GetGetMethod(true);

            if (sort == null || sort.IsGenericMethod || sort.ReturnType != typeof(void) ||
                root == null || root.FieldType != typeof(GameObject) ||
                getUpdate == null || getUpdate.IsStatic || update.GetIndexParameters().Length != 0 ||
                buttonType.FullName != ButtonName ||
                getGameObject == null || getGameObject.IsStatic || gameObject.GetIndexParameters().Length != 0 ||
                gameObject.PropertyType != typeof(GameObject))
            {
                if (!unsupportedReported)
                {
                    unsupportedReported = true;
                    UnityEngine.Debug.LogWarning("[CustomizeGeyserPortable] Mod Manager UI guard not installed: unsupported member signatures in " + builder.Assembly.FullName);
                }
                return;
            }

            rootField = root;
            updateGetter = getUpdate;
            gameObjectGetter = getGameObject;
            MethodInfo prefix = typeof(ModManagerCompatibility).GetMethod("BeforeSortButtons", BindingFlags.Static | BindingFlags.NonPublic);
            harmony.Patch(sort, new HarmonyMethod(prefix));
            installed = true;
            UnityEngine.Debug.Log("[CustomizeGeyserPortable] Mod Manager disposed-UI guard installed.");
        }

        private static bool BeforeSortButtons(object __instance)
        {
            if (__instance == null) return SkipDisposedUi();
            GameObject root = (GameObject)rootField.GetValue(__instance);
            // Unity's implicit bool detects destroyed native objects even when
            // the managed wrapper is non-null (also supported by OniMoono).
            if (!root) return SkipDisposedUi();
            object update = updateGetter.Invoke(__instance, null);
            if (update == null) return SkipDisposedUi();
            GameObject button = (GameObject)gameObjectGetter.Invoke(update, null);
            if (!button) return SkipDisposedUi();
            return true;
        }

        private static bool SkipDisposedUi()
        {
            if (!staleReported)
            {
                staleReported = true;
                UnityEngine.Debug.Log("[CustomizeGeyserPortable] Skipped delayed Mod Manager sort for disposed UI.");
            }
            return false;
        }
    }
}
