using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using p3rpc.ui.colorfulcutins.Configuration;
using Reloaded.Mod.Interfaces;
using Reloaded.Mod.Interfaces.Internal;
using UnrealEssentials.Interfaces;

namespace p3rpc.ui.colorfulcutins;

public class Mod : IMod
{
    private const string FemcModId = "p3rpc.femc";

    private IModLoader? _modLoader;
    private ILogger? _logger;
    private IModConfig? _modConfig;
    private Config? _configuration;

    public void StartEx(IModLoaderV1 loader, IModConfigV1 modConfig)
    {
        try
        {
            _modLoader = (IModLoader)loader;
            _modConfig = (IModConfig)modConfig;
            _logger = _modLoader.GetLogger() as ILogger;

            var configurator = new Configurator(_modLoader.GetModConfigDirectory(_modConfig.ModId));
            _configuration = configurator.GetConfiguration<Config>(0);

            var unrealController = _modLoader.GetController<IUnrealEssentials>();
            if (unrealController == null || !unrealController.TryGetTarget(out var unrealEssentials))
            {
                _logger?.WriteLine("[Colorful Cut-ins] Unable to get controller for Unreal Essentials; cut-ins will not load.");
                return;
            }

            var modDir = _modLoader.GetDirectoryForModId(_modConfig.ModId);
            var morbiusDir = Path.Combine(modDir, "morbius");

            bool femcActive = IsModActive(FemcModId);
            bool skipMakoto = _configuration.AutoFemcCompatibility && femcActive;
            bool skipElizabeth = _configuration.AutoFemcCompatibility && femcActive && IsFemcTheodoreEnabled();

            if (femcActive)
            {
                if (_configuration.AutoFemcCompatibility)
                {
                    _logger?.WriteLine("[Colorful Cut-ins] Femc Reloaded Project (p3rpc.femc) detected — skipping Makoto cut-in to preserve Kotone's cut-in.");
                    if (skipElizabeth)
                        _logger?.WriteLine("[Colorful Cut-ins] FEMC Theodore option detected — skipping Elizabeth cut-in to preserve Theodore's cut-in.");
                }
                else
                {
                    _logger?.WriteLine("[Colorful Cut-ins] Femc Reloaded Project detected, but AutoFemcCompatibility is disabled in config.");
                }
            }

            void Mount(string folderName)
            {
                var fullPath = Path.Combine(morbiusDir, folderName);
                if (Directory.Exists(fullPath))
                    unrealEssentials.AddFromFolder(fullPath);
            }

            // Upscaled vanilla cast cut-ins
            if (_configuration.EnableMakoto && !skipMakoto) Mount("Makoto");
            if (_configuration.EnableFuuka) Mount("Fuuka");
            if (_configuration.EnableChidori) Mount("Chidori");
            if (_configuration.EnableJoker) Mount("Joker");

            // Original Colorful Cut-ins cast & color variants
            if (_configuration.WhichColorYukari == Config.ColorYukari.Pink) Mount("Yukari");
            if (_configuration.WhichColorJunpei == Config.ColorJunpei.DarkBlue) Mount("Junpei");

            if (_configuration.WhichColorAkihiko == Config.ColorAkihiko.Grey) Mount("Grey Akihiko");
            else if (_configuration.WhichColorAkihiko == Config.ColorAkihiko.Green) Mount("Green Akihiko");

            if (_configuration.WhichColorMitsuru == Config.ColorMitsuru.Magenta) Mount("Mitsuru");
            if (_configuration.WhichColorAigis == Config.ColorAigis.Yellow) Mount("Aigis");

            if (_configuration.WhichColorKoromaru == Config.ColorKoromaru.Grey) Mount("Grey Koromaru");
            else if (_configuration.WhichColorKoromaru == Config.ColorKoromaru.Red) Mount("Red Koromaru");

            if (_configuration.WhichColorKen == Config.ColorKen.Orange) Mount("Ken");
            if (_configuration.WhichColorShinjiro == Config.ColorShinjiro.Red) Mount("Shinjiro");
            if (_configuration.WhichColorTakaya == Config.ColorTakaya.Purple) Mount("Takaya");
            if (_configuration.WhichColorJin == Config.ColorJin.Green) Mount("Jin");
            if (_configuration.WhichColorAigisAnswer == Config.ColorAigisAnswer.Yellow) Mount("Aigis Answer");
            if (_configuration.WhichColorMetis == Config.ColorMetis.Lavender) Mount("Metis");

            if (_configuration.WhichColorElizabeth == Config.ColorElizabeth.VelvetBlue && !skipElizabeth)
                Mount("Elizabeth");
        }
        catch (Exception ex)
        {
            _logger?.WriteLine($"[Colorful Cut-ins] Startup error: {ex}");
        }
    }

    private bool IsModActive(string modId)
    {
        if (_modLoader == null) return false;
        try
        {
            var enabled = _modLoader.GetAppConfig()?.EnabledMods;
            if (enabled != null && enabled.Any(id => string.Equals(id, modId, StringComparison.OrdinalIgnoreCase)))
                return true;
        }
        catch { }

        try
        {
            return _modLoader.GetActiveMods()
                .Any(m => string.Equals(m.Generic.ModId, modId, StringComparison.OrdinalIgnoreCase));
        }
        catch
        {
            return false;
        }
    }

    private bool IsFemcTheodoreEnabled()
    {
        if (_modLoader == null) return true;
        try
        {
            var femcConfigDir = _modLoader.GetModConfigDirectory(FemcModId);
            var femcConfigPath = Path.Combine(femcConfigDir, "Config.json");
            if (!File.Exists(femcConfigPath))
                return true; // FEMC's default for TheodorefromAlvinandTheChipmunks is true

            using var doc = JsonDocument.Parse(File.ReadAllText(femcConfigPath));
            if (doc.RootElement.TryGetProperty("TheodorefromAlvinandTheChipmunks", out var prop)
                && (prop.ValueKind == JsonValueKind.True || prop.ValueKind == JsonValueKind.False))
            {
                return prop.GetBoolean();
            }
            return true;
        }
        catch
        {
            return true;
        }
    }

    public void Start(IModLoaderV1 loader) { }
    public void Suspend() { }
    public void Resume() { }
    public void Unload() { }
    public bool CanUnload() => false;
    public bool CanSuspend() => false;
    public Action Disposing => () => { };
}
