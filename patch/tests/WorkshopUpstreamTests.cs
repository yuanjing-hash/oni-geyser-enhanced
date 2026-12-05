using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text;
using CustomizeGeyserPortable;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

internal static class WorkshopUpstreamTests
{
    private static int assertions;
    private static void Assert(bool value, string message) { assertions++; if (!value) throw new Exception(message); }
    public static int Main(string[] args)
    {
        try
        {
            string fixture = Path.GetFullPath(args[0]);
            string managed = Path.GetFullPath(args[1]);
            string gameRoot = Path.Combine(fixture, "game-root");
            string config = Path.Combine(gameRoot, "mods", "CustomizeGeyser.json");
            AppDomain.CurrentDomain.AssemblyResolve += (sender, request) => {
                string name = new AssemblyName(request.Name).Name + ".dll";
                string local = Path.Combine(fixture,name);
                if (File.Exists(local)) return Assembly.LoadFrom(local);
                string dependency = Path.Combine(managed,name);
                return File.Exists(dependency) ? Assembly.LoadFrom(dependency) : null;
            };
            Global.Instance = new Global { modManager = new KMod.Manager() };
            Global.Instance.modManager.mods.Add(new KMod.Mod { label = new KMod.Label { id="fixture" }, staticID="CustomizeGeyser", ContentPath=fixture, ActiveDlcEnabled=true });
            Assembly upstream = Assembly.LoadFrom(Path.Combine(fixture,"CustomizeGeyser.dll"));
            Type stateType = upstream.GetType("CustomizeGeyser.CustomizeGeyserState",true);
            Type settingsType = stateType.BaseType;
            Assert(!File.Exists(config),"Fixture starts with no configuration.");
            RuntimeHelpers.RunClassConstructor(settingsType.TypeHandle);
            object initial = settingsType.GetField("Instance",BindingFlags.Static|BindingFlags.Public).GetValue(null);
            Assert(initial != null, "Real upstream singleton initialized after bootstrap.");
            Assert(((IList)stateType.GetProperty("Geysers").GetValue(initial,null)).Count==57,"Real typed loader reads all 57 bundled definitions.");
            foreach (string flag in new[] {"GenerateFoodGeysers", "GenerateResourceReservoirs"})
            {
                PropertyInfo property = stateType.GetProperty(flag);
                Assert(!(bool)property.GetValue(initial, null), "Category starts disabled: " + flag);
                Assert(property.GetCustomAttributes(false).Any(a => a.GetType().FullName == "PeterHan.PLib.Options.OptionAttribute"),
                    "Existing Mod Manager registers the new checkbox: " + flag);
            }
            byte[] expected=File.ReadAllBytes(Path.Combine(fixture,"defaults","CustomizeGeyser.json"));
            Assert(File.ReadAllBytes(config).SequenceEqual(expected),"Upstream TryLoad did not invoke destructive TrySave/default fallback.");
            MethodInfo load=settingsType.GetMethod("TryLoad",BindingFlags.Static|BindingFlags.Public);

            JObject customized=JObject.Parse(File.ReadAllText(config));
            customized["Version"]=12;
            customized["CustomRoot"]=JObject.Parse("{\"future\":true}");
            customized["GenerateFoodGeysers"]=true;
            JArray rows=(JArray)customized["Geysers"];
            ((JObject)rows[0])["minRatePerCycle"]=123.45;
            ((JObject)rows[0])["CustomRow"]=77;
            File.WriteAllText(config,customized.ToString(),new UTF8Encoding(false));
            WorkshopEntry.Ensure(gameRoot);
            byte[] before=File.ReadAllBytes(config);
            object loaded=load.Invoke(null,new object[]{config});
            Assert((int)stateType.GetProperty("Version").GetValue(loaded,null)==13,"Prepared legacy version is loaded as version13.");
            object first=((IList)stateType.GetProperty("Geysers").GetValue(loaded,null))[0];
            Assert(Math.Abs(Convert.ToDouble(first.GetType().GetField("minRatePerCycle").GetValue(first))-123.45)<0.01,"Actual Single field receives preserved custom rate.");
            Assert(File.ReadAllBytes(config).SequenceEqual(before),"Actual TryLoad leaves normalized config and unknown fields byte-identical.");
            JObject stored=JObject.Parse(File.ReadAllText(config));
            Assert((bool)stored["CustomRoot"]["future"] && (int)stored["Geysers"][0]["CustomRow"]==77,"Unknown fields survive actual upstream load.");
            Assert((bool)stateType.GetProperty("GenerateFoodGeysers").GetValue(loaded, null) &&
                   !(bool)stateType.GetProperty("GenerateResourceReservoirs").GetValue(loaded, null), "Typed options retain separate values on load.");
            stateType.GetProperty("GenerateResourceReservoirs").SetValue(loaded, true, null);
            JObject persistedOptions = JObject.Parse(JsonConvert.SerializeObject(loaded));
            Assert((bool)persistedOptions["GenerateFoodGeysers"] && (bool)persistedOptions["GenerateResourceReservoirs"],
                "Both checkboxes serialize through the existing options object.");

            foreach(string bad in new[]{"{\"Version\":13,\"Geysers\":[{\"id\":\"unknown\",\"shape\":\"bad\"}]}",
                "{\"Version\":13,\"Geysers\":[{\"id\":\"unknown\",\"width\":999999999999}]}",
                "{\"Version\":13,\"Geysers\":[],\"RNGTable\":{\"steam\":\"bad\"}}"})
            {
                File.WriteAllText(config,bad,new UTF8Encoding(false));
                WorkshopEntry.Ensure(gameRoot);
                before=File.ReadAllBytes(config);
                loaded=load.Invoke(null,new object[]{config});
                Assert(((IList)stateType.GetProperty("Geysers").GetValue(loaded,null)).Count==57,"Recovered malformed typed input loads all 57 through real upstream.");
                Assert(File.ReadAllBytes(config).SequenceEqual(before),"No silent upstream fallback after typed recovery.");
            }
            Console.WriteLine("PASS "+assertions+" actual upstream BaseSettings cctor/TryLoad/JsonTool assertions; fixture paths only; TrySave/OnError guarded.");
            return 0;
        }
        catch(Exception error) { Console.Error.WriteLine(error);return 1; }
    }
}
