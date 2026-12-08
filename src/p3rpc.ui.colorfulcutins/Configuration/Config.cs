using System.ComponentModel;

namespace p3rpc.ui.colorfulcutins.Configuration;

public class Config : Configurable<Config>
{
    public enum ColorYukari { Pink, Original }
    public enum ColorJunpei { DarkBlue, Original }
    public enum ColorAkihiko { Grey, Green, Original }
    public enum ColorMitsuru { Magenta, Original }
    public enum ColorAigis { Yellow, Original }
    public enum ColorKoromaru { Grey, Red, Original }
    public enum ColorKen { Orange, Original }
    public enum ColorShinjiro { Red, Original }
    public enum ColorTakaya { Purple, Original }
    public enum ColorJin { Green, Original }
    public enum ColorAigisAnswer { Yellow, Original }
    public enum ColorMetis { Lavender, Original }
    public enum ColorElizabeth { VelvetBlue, Original }

    [Category("Compatibility")]
    [DisplayName("Auto FEMC Reloaded Compatibility")]
    [Description("Automatically disables Makoto's cut-in (and Elizabeth's if Theodore is enabled in FEMC) when Femc Reloaded Project (p3rpc.femc) is active.")]
    [DefaultValue(true)]
    public bool AutoFemcCompatibility { get; set; } = true;

    [Category("Upscaled Vanilla Cut-ins")]
    [DisplayName("Makoto (Protagonist)")]
    [Description("Enable upscaled cut-in for Makoto Yuki (auto-disabled when FEMC Reloaded Project is active).")]
    [DefaultValue(true)]
    public bool EnableMakoto { get; set; } = true;

    [Category("Upscaled Vanilla Cut-ins")]
    [DisplayName("Fuuka")]
    [Description("Enable upscaled cut-in for Fuuka Yamagishi.")]
    [DefaultValue(true)]
    public bool EnableFuuka { get; set; } = true;

    [Category("Upscaled Vanilla Cut-ins")]
    [DisplayName("Chidori")]
    [Description("Enable upscaled cut-in for Chidori Yoshino.")]
    [DefaultValue(true)]
    public bool EnableChidori { get; set; } = true;

    [Category("Upscaled Vanilla Cut-ins")]
    [DisplayName("Joker (Episode Aigis)")]
    [Description("Enable upscaled cut-in for Joker in Episode Aigis.")]
    [DefaultValue(true)]
    public bool EnableJoker { get; set; } = true;

    [Category("BG Colour")]
    [DisplayName("Yukari")]
    [Description("Change the colour of Yukari's cut-in bg")]
    [DefaultValue(ColorYukari.Pink)]
    public ColorYukari WhichColorYukari { get; set; } = ColorYukari.Pink;

    [Category("BG Colour")]
    [DisplayName("Junpei")]
    [Description("Change the colour of Junpei's cut-in bg")]
    [DefaultValue(ColorJunpei.DarkBlue)]
    public ColorJunpei WhichColorJunpei { get; set; } = ColorJunpei.DarkBlue;

    [Category("BG Colour")]
    [DisplayName("Akihiko")]
    [Description("Change the colour of Akihiko's cut-in bg")]
    [DefaultValue(ColorAkihiko.Grey)]
    public ColorAkihiko WhichColorAkihiko { get; set; } = ColorAkihiko.Grey;

    [Category("BG Colour")]
    [DisplayName("Mitsuru")]
    [Description("Change the colour of Mitsuru's cut-in bg")]
    [DefaultValue(ColorMitsuru.Magenta)]
    public ColorMitsuru WhichColorMitsuru { get; set; } = ColorMitsuru.Magenta;

    [Category("BG Colour")]
    [DisplayName("Aigis")]
    [Description("Change the colour of Aigis's cut-in bg")]
    [DefaultValue(ColorAigis.Yellow)]
    public ColorAigis WhichColorAigis { get; set; } = ColorAigis.Yellow;

    [Category("BG Colour")]
    [DisplayName("Koromaru")]
    [Description("Change the colour of Koromaru's cut-in bg")]
    [DefaultValue(ColorKoromaru.Grey)]
    public ColorKoromaru WhichColorKoromaru { get; set; } = ColorKoromaru.Grey;

    [Category("BG Colour")]
    [DisplayName("Ken")]
    [Description("Change the colour of Ken's cut-in bg")]
    [DefaultValue(ColorKen.Orange)]
    public ColorKen WhichColorKen { get; set; } = ColorKen.Orange;

    [Category("BG Colour")]
    [DisplayName("Shinjiro")]
    [Description("Change the colour of Shinjiro's cut-in bg")]
    [DefaultValue(ColorShinjiro.Red)]
    public ColorShinjiro WhichColorShinjiro { get; set; } = ColorShinjiro.Red;

    [Category("BG Colour")]
    [DisplayName("Takaya")]
    [Description("Change the colour of Takaya's cut-in bg")]
    [DefaultValue(ColorTakaya.Purple)]
    public ColorTakaya WhichColorTakaya { get; set; } = ColorTakaya.Purple;

    [Category("BG Colour")]
    [DisplayName("Jin")]
    [Description("Change the colour of Jin's cut-in bg")]
    [DefaultValue(ColorJin.Green)]
    public ColorJin WhichColorJin { get; set; } = ColorJin.Green;

    [Category("BG Colour")]
    [DisplayName("Aigis (Episode Aigis)")]
    [Description("Change the colour of Aigis' cut-in bg during Episode Aigis")]
    [DefaultValue(ColorAigisAnswer.Yellow)]
    public ColorAigisAnswer WhichColorAigisAnswer { get; set; } = ColorAigisAnswer.Yellow;

    [Category("BG Colour")]
    [DisplayName("Metis")]
    [Description("Change the colour of Metis' cut-in bg")]
    [DefaultValue(ColorMetis.Lavender)]
    public ColorMetis WhichColorMetis { get; set; } = ColorMetis.Lavender;

    [Category("BG Colour")]
    [DisplayName("Elizabeth")]
    [Description("Change the colour of Elizabeth's cut-in bg")]
    [DefaultValue(ColorElizabeth.VelvetBlue)]
    public ColorElizabeth WhichColorElizabeth { get; set; } = ColorElizabeth.VelvetBlue;
}
