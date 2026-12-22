using UnrealBuildTool;

public class PlantsCollectGameEditorTarget : TargetRules
{
	public PlantsCollectGameEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("PlantsCollectGame");
	}
}
