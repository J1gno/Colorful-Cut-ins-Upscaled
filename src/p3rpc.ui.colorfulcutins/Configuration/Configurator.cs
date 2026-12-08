using System;
using System.IO;
using Reloaded.Mod.Interfaces;

namespace p3rpc.ui.colorfulcutins.Configuration;

public class Configurator : IConfiguratorV3
{
    public string? ModFolder { get; private set; }
    public string? ConfigFolder { get; private set; }
    public ConfiguratorContext Context { get; private set; }

    private IUpdatableConfigurable[]? _configurations;
    public IUpdatableConfigurable[] Configurations => _configurations ??= MakeConfigurations();

    public Configurator() { }
    public Configurator(string configDirectory) => ConfigFolder = configDirectory;

    private IUpdatableConfigurable[] MakeConfigurations()
    {
        var dir = ConfigFolder ?? AppContext.BaseDirectory;
        return new IUpdatableConfigurable[]
        {
            Config.FromFile(Path.Combine(dir, "Config.json"), "Default Config")
        };
    }

    public void SetModDirectory(string modDirectory) => ModFolder = modDirectory;
    public void SetConfigDirectory(string configDirectory) => ConfigFolder = configDirectory;
    public void SetContext(in ConfiguratorContext context) => Context = context;

    public IConfigurable[] GetConfigurations() => Configurations;
    public bool TryRunCustomConfiguration() => false;

    public void Migrate(string oldDirectory, string newDirectory) { }

    public TType GetConfiguration<TType>(int index) => (TType)Configurations[index];
}
