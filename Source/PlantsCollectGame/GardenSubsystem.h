#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "GameFramework/SaveGame.h"
#include "Math/RandomStream.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Templates/Function.h"
#include "Templates/UniquePtr.h"
#include "Battle.h"
#include "GardenTypes.h"
#include "GardenSubsystem.generated.h"

UCLASS()
class UGardenSaveGame : public USaveGame
{
	GENERATED_BODY()

public:
	UPROPERTY() FGardenState State;
	UPROPERTY() FDateTime SavedAt;
};

/** Owns the garden: runs it on wall-clock time, so it also lives while the game is closed or in the background. */
UCLASS()
class UGardenSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	const FGardenState& GetState() const { return State; }
	const FString& GetMessage() const { return Message; }

	/** Runs a player action, shows its message and saves. */
	void Run(TFunctionRef<FString(FGardenState&, FRandomStream&)> Action);

	/** Testing aid: fast-forwards the garden. */
	void SkipHours(float Hours);

	// Squad: pots whose plants go to the next battle.
	bool IsInSquad(int32 Pot) const;
	void ToggleSquad(int32 Pot);

	/** The running battle, or null while in the garden. */
	const FBattle* GetBattle() const { return Battle.Get(); }
	/** Changes with every new battle. */
	int32 GetBattleSerial() const { return BattleSerial; }
	void StartBattle();
	void BattleAction(TFunctionRef<void(FBattle&)> Action);
	void TickBattle(float DeltaTime);
	void OpenPod(int32 Pod);
	void CloseBattle();

private:
	bool Tick(float DeltaTime);
	void CatchUp();
	void Save();

	/** Once the battle is over, brings its results into the garden. */
	void ApplyBattleResult();

	UPROPERTY() FGardenState State;

	FString Message;
	TArray<int32> Squad;
	TUniquePtr<FBattle> Battle;
	bool bResultApplied = false;
	int32 BattleSerial = 0;
	FDateTime LastUpdate;
	FDateTime LastSave;
	FRandomStream Random;
	FTSTicker::FDelegateHandle TickHandle;
};
