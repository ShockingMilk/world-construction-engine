using UnrealBuildTool;

public class WCEBridgeEditor : ModuleRules
{
    public WCEBridgeEditor(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "CoreUObject",
                "Engine"
            }
        );

        PrivateDependencyModuleNames.AddRange(
            new string[]
            {
                "Slate",
                "SlateCore",
                "UnrealEd",
                "LevelEditor",
                "DesktopPlatform",
                "Projects",
                "ToolMenus",
                "PythonScriptPlugin",
                "Json"
            }
        );
    }
}
