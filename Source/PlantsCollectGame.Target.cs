using UnrealBuildTool;

public class PlantsCollectGameTarget : TargetRules
{
	public PlantsCollectGameTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("PlantsCollectGame");
	}
}
