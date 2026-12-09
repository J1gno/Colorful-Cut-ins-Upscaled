using System;
using System.ComponentModel;
using System.IO;
using System.Text.Json;
using System.Text.Json.Serialization;
using Reloaded.Mod.Interfaces;

namespace p3rpc.ui.colorfulcutins.Configuration;

public class Configurable<TParentType> : IUpdatableConfigurable where TParentType : Configurable<TParentType>, new()
{
    public static readonly JsonSerializerOptions SerializerOptions = new()
    {
        Converters = { new JsonStringEnumConverter() },
        WriteIndented = true,
        ReadCommentHandling = JsonCommentHandling.Skip,
        AllowTrailingCommas = true,
    };

    public event Action<IUpdatableConfigurable>? ConfigurationUpdated;

    [JsonIgnore]
    [Browsable(false)]
    public string? FilePath { get; set; }

    [JsonIgnore]
    [Browsable(false)]
    public string ConfigName { get; set; } = "Default Config";

    [JsonIgnore]
    [Browsable(false)]
    public Action? Save { get; set; }

    private FileSystemWatcher? _watcher;

    public static TParentType FromFile(string filePath, string configName)
    {
        TParentType config;
        if (File.Exists(filePath))
        {
            try
            {
                var json = File.ReadAllText(filePath);
                config = JsonSerializer.Deserialize<TParentType>(json, SerializerOptions) ?? new TParentType();
            }
            catch
            {
                config = new TParentType();
            }
        }
        else
        {
            config = new TParentType();
        }

        config.FilePath = filePath;
        config.ConfigName = configName;
        config.Save = config.OnSave;
        if (!File.Exists(filePath))
            config.OnSave();
        config.MakeConfigWatcher();
        return config;
    }

    private void MakeConfigWatcher()
    {
        try
        {
            if (string.IsNullOrEmpty(FilePath)) return;
            var dir = Path.GetDirectoryName(FilePath);
            var file = Path.GetFileName(FilePath);
            if (string.IsNullOrEmpty(dir) || string.IsNullOrEmpty(file)) return;

            Directory.CreateDirectory(dir);
            _watcher = new FileSystemWatcher(dir, file)
            {
                EnableRaisingEvents = true,
                NotifyFilter = NotifyFilters.LastWrite,
            };
            _watcher.Changed += (_, _) =>
            {
                try
                {
                    var updated = JsonSerializer.Deserialize<TParentType>(File.ReadAllText(FilePath), SerializerOptions);
                    if (updated != null)
                    {
                        updated.FilePath = FilePath;
                        updated.ConfigName = ConfigName;
                        updated.Save = OnSave;
                        ConfigurationUpdated?.Invoke(updated);
                    }
                }
                catch
                {
                    // Ignore transient file lock while editor writes Config.json
                }
            };
        }
        catch
        {
            // Never crash host process if FileSystemWatcher cannot bind
        }
    }

    private void OnSave()
    {
        try
        {
            if (string.IsNullOrEmpty(FilePath)) return;
            var dir = Path.GetDirectoryName(FilePath);
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
            File.WriteAllText(FilePath, JsonSerializer.Serialize((TParentType)this, SerializerOptions));
        }
        catch
        {
            // Ignore transient file lock on Config.json
        }
    }
}
