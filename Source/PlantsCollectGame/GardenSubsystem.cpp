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
