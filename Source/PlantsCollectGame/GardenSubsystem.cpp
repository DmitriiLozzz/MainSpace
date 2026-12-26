#include "GardenSubsystem.h"

#include "GardenRules.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	const TCHAR* const SaveSlot = TEXT("Garden");
}

void UGardenSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Random.GenerateNewSeed();
	LastUpdate = FDateTime::UtcNow();

	if (const UGardenSaveGame* Loaded = Cast<UGardenSaveGame>(UGameplayStatics::LoadGameFromSlot(SaveSlot, 0)))
	{
		State = Loaded->State;
		LastUpdate = Loaded->SavedAt;
		GardenRules::Sanitize(State);
		Message = TEXT("С возвращением! Растения вас ждали");
	}
	else
	{
		GardenRules::InitNewGarden(State);
		Message = TEXT("Посадите первое семечко");
	}

	CatchUp();
	Save();
	TickHandle = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UGardenSubsystem::Tick), 1.f);
}

void UGardenSubsystem::Deinitialize()
{
	FTSTicker::GetCoreTicker().RemoveTicker(TickHandle);
	CatchUp();
	Save();
	Super::Deinitialize();
}

void UGardenSubsystem::Run(TFunctionRef<FString(FGardenState&, FRandomStream&)> Action)
{
	CatchUp();
	Message = Action(State, Random);
	Save();
}

void UGardenSubsystem::SkipHours(float Hours)
{
	CatchUp();
	GardenRules::Advance(State, Hours * 3600.0, Random);
	Message = State.bVacation ? TEXT("Отпуск: время в саду стоит") : TEXT("Время прошло");
	Save();
}

bool UGardenSubsystem::IsInSquad(int32 Pot) const
{
	return Squad.Contains(Pot) && State.Pots.IsValidIndex(Pot) && GardenRules::CanFight(State.Pots[Pot]);
}

void UGardenSubsystem::ToggleSquad(int32 Pot)
{
	if (Squad.Contains(Pot))
	{
		Squad.Remove(Pot);
		return;
	}
	Squad.RemoveAll([this](int32 Member) { return !IsInSquad(Member); });
	if (Squad.Num() >= FBattle::SquadLimit)
	{
		Message = TEXT("В отряде уже трое");
		return;
	}
	Squad.Add(Pot);
}

void UGardenSubsystem::StartBattle()
{
	CatchUp();
	Squad.RemoveAll([this](int32 Member) { return !IsInSquad(Member); });
	if (Battle.IsValid() || Squad.Num() == 0)
	{
		Message = TEXT("Сначала добавьте растения в отряд");
		return;
	}
	Battle = MakeUnique<FBattle>();
	Battle->Start(State, Squad, Random.RandRange(1, 1000000000));
	bResultApplied = false;
	++BattleSerial;
}

void UGardenSubsystem::BattleAction(TFunctionRef<void(FBattle&)> Action)
{
	if (Battle.IsValid())
	{
		Action(*Battle);
		ApplyBattleResult();
	}
}

void UGardenSubsystem::TickBattle(float DeltaTime)
{
	if (Battle.IsValid())
	{
		Battle->Tick(DeltaTime);
		ApplyBattleResult();
	}
}

void UGardenSubsystem::ApplyBattleResult()
{
	if (bResultApplied || !Battle->IsOver())
	{
		return;
	}
	bResultApplied = true;
	for (const FBattleUnit& Unit : Battle->Units)
	{
		if (Unit.bPlayer && State.Pots.IsValidIndex(Unit.Pot) && State.Pots[Unit.Pot].bOccupied)
		{
			GardenRules::AfterBattle(State.Pots[Unit.Pot], Unit.IsAlive());
		}
	}
	for (const FGardenSeed& Seed : Battle->FoundSeeds)
	{
		GardenRules::AddSeed(State, Seed);
	}
	State.Coins += Battle->Coins;
	// A defeat steps back one stage, so the player can always gather strength.
	State.Stage = Battle->Phase == EBattlePhase::Won ? State.Stage + 1 : FMath::Max(1, State.Stage - 1);
	Message = FString::Printf(TEXT("Отряд вернулся в каюту, заработано монет: %d. Подлечите бойцов"), Battle->Coins);
	Save();
}

void UGardenSubsystem::OpenPod(int32 Pod)
{
	if (!Battle.IsValid() || Battle->ChosenPod != INDEX_NONE || !Battle->Pods.IsValidIndex(Pod))
	{
		return;
	}
	Battle->ChosenPod = Pod;
	const FGardenSeed& Seed = Battle->Pods[Pod];
	State.Pity = Seed.MinRarity >= EPlantRarity::Legendary ? 0 : State.Pity + 1;
	Message = GardenRules::AddSeed(State, Seed) ? TEXT("Посадите добытое семечко!") : TEXT("Мешочек семян полон, семечко потеряно");
	Save();
}

void UGardenSubsystem::CloseBattle()
{
	if (Battle.IsValid() && Battle->IsOver())
	{
		Battle.Reset();
	}
}

bool UGardenSubsystem::Tick(float DeltaTime)
{
	CatchUp();
	if ((LastUpdate - LastSave).GetTotalSeconds() > 30.0)
	{
		Save();
	}
	return true;
}

void UGardenSubsystem::CatchUp()
{
	// If the clock was moved back, Advance ignores the negative time.
	const FDateTime Now = FDateTime::UtcNow();
	GardenRules::Advance(State, (Now - LastUpdate).GetTotalSeconds(), Random);
	LastUpdate = Now;
}

void UGardenSubsystem::Save()
{
	UGardenSaveGame* SaveGame = NewObject<UGardenSaveGame>();
	SaveGame->State = State;
	SaveGame->SavedAt = LastUpdate;
	UGameplayStatics::SaveGameToSlot(SaveGame, SaveSlot, 0);
	LastSave = LastUpdate;
}
