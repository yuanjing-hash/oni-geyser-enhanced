using System;
using System.Linq;
using System.Reflection;
using CustomizeGeyserPortable;
using HarmonyLib;
using UnityEngine;

internal static class CompatibilityTests
{
    private static int assertions;
    private static Type builderType;
    private static Type buttonType;
    private static MethodInfo invoke;
    private static void Assert(bool value, string message)
    {
        assertions++;
        if (!value) throw new Exception(message);
    }

    private static object NewBuilder(GameObject root, GameObject update)
    {
        object builder = Activator.CreateInstance(builderType);
        builderType.GetField("RootContainer").SetValue(builder, root);
        object button = Activator.CreateInstance(buttonType);
        buttonType.GetField("Backing").SetValue(button, update);
        builderType.GetProperty("UpdateButton").SetValue(builder, button, null);
        return builder;
    }

    private static int Calls(object builder) { return (int)builderType.GetField("SortCalls").GetValue(builder); }
    private static bool ContainsException<T>(Exception error) where T : Exception
    {
        while (error != null) { if (error is T) return true; error = error.InnerException; }
        return false;
    }

    public static int Main(string[] args)
    {
        try
        {
            var harmony = new Harmony("CustomizeGeyserPortable.CompatibilityTests");
            if (args[0] == "absent")
            {
                ModManagerCompatibility.Install(harmony);
                ModManagerCompatibility.Install(harmony);
                Assert(!Harmony.GetAllPatchedMethods().Any(), "Optional absence must install no patches.");
                Assert(Debug.Messages.Count == 0, "Optional absence should not warn.");
            }
            else
            {
                ModManagerCompatibility.Install(harmony);
                Assert(!Harmony.GetAllPatchedMethods().Any(), "No target loaded yet: defer optional installation.");
                Assembly fixture = Assembly.LoadFrom(args[1]);
                builderType = fixture.GetType("Ony.OxygenNotIncluded.ModManager.ModVisualBuilder", true);
                buttonType = fixture.GetType("Ony.OxygenNotIncluded.ModManager.ButtonInfo", true);
                invoke = builderType.GetMethod("InvokeSort");
                MethodInfo target = builderType.GetMethod("SortButtons", BindingFlags.NonPublic | BindingFlags.Instance);

                if (args[0] == "unsupported")
                {
                    ModManagerCompatibility.Install(harmony);
                    ModManagerCompatibility.Install(harmony);
                    Assert(Harmony.GetPatchInfo(target) == null, "Unsupported signature must not be patched.");
                    Assert(Debug.Messages.Count(x => x.Contains("unsupported member signatures")) == 1, "Warn once about unsupported shape.");
                }
                else
                {
                    GameObject root = new GameObject();
                    foreach (string name in new[] { "patreon-logo", "github-logo", "discord-logo", "DiscordLogo" }) root.Children.Add(name, new GameObject());
                    GameObject update = new GameObject();
                    update.StoredTransform.Index = 5;
                    object live = NewBuilder(root, update);
                    invoke.Invoke(live, null);
                    Assert(Calls(live) == 1 && root.Children.Values.All(x => x.StoredTransform.Index == 4), "Fixture must retain original healthy sort behavior.");

                    GameObject dead = new GameObject { Alive = false };
                    Assert(!ReferenceEquals(dead, null), "A destroyed wrapper must remain CLR non-null.");
                    object stale = NewBuilder(root, dead);
                    bool reproduced = false;
                    try { invoke.Invoke(stale, null); } catch (Exception error) { reproduced = ContainsException<NullReferenceException>(error); }
                    Assert(reproduced, "The old callback must reproduce the destroyed-object failure before patching.");

                    ModManagerCompatibility.Install(harmony);
                    ModManagerCompatibility.Install(harmony);
                    var patches = Harmony.GetPatchInfo(target);
                    Assert(patches != null && patches.Prefixes.Count(x => x.owner == harmony.Id) == 1, "Repeated install must register exactly one prefix.");
                    invoke.Invoke(live, null);
                    Assert(Calls(live) == 2 && root.Children.Values.All(x => x.StoredTransform.Index == 4), "Patched healthy UI must execute the original sort unchanged.");
                    invoke.Invoke(stale, null);
                    Assert(Calls(stale) == 0, "Destroyed update button must skip original sort.");

                    object deadRoot = NewBuilder(dead, update);
                    invoke.Invoke(deadRoot, null);
                    Assert(Calls(deadRoot) == 0, "Destroyed root must skip before any transform access.");
                    object nullRoot = NewBuilder(null, update);
                    invoke.Invoke(nullRoot, null);
                    Assert(Calls(nullRoot) == 0, "Null root must skip.");
                    object nullGameObject = NewBuilder(root, null);
                    invoke.Invoke(nullGameObject, null);
                    Assert(Calls(nullGameObject) == 0, "Null button GameObject must skip.");
                    object nullButton = NewBuilder(root, update);
                    builderType.GetProperty("UpdateButton").SetValue(nullButton, null, null);
                    invoke.Invoke(nullButton, null);
                    Assert(Calls(nullButton) == 0, "Null ButtonInfo must skip.");

                    // Removal is normal while the remaining root is live.
                    root.Children["github-logo"].Alive = false;
                    root.Children.Remove("discord-logo");
                    invoke.Invoke(live, null);
                    Assert(Calls(live) == 3, "Independently removed logos must not suppress live sorting.");
                    Assert(Debug.Messages.Count(x => x.Contains("Skipped delayed")) == 1, "Stale callback logging must be bounded.");

                    object brokenGetter = NewBuilder(root, update);
                    object getterButton = builderType.GetProperty("UpdateButton").GetValue(brokenGetter, null);
                    buttonType.GetField("ThrowOnAccess").SetValue(getterButton, true);
                    bool unrelatedPropagated = false;
                    try { invoke.Invoke(brokenGetter, null); } catch (Exception error) { unrelatedPropagated = ContainsException<InvalidOperationException>(error); }
                    Assert(unrelatedPropagated, "Unrelated callback errors must not be swallowed.");
                }
            }
            Console.WriteLine("PASS " + args[0] + " (" + assertions + " assertions; actual compiled helper and Harmony, fixture Unity lifetime)");
            return 0;
        }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}
