#include "GardenGameMode.h"

#include "ArenaActor.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GardenSubsystem.h"
#include "SBattleWidget.h"
#include "SGardenWidget.h"
#include "Widgets/SOverlay.h"

AGardenGameMode::AGardenGameMode()
{
	DefaultPawnClass = nullptr;
}

void AGardenGameMode::BeginPlay()
{
	Super::BeginPlay();

	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	UGardenSubsystem* Garden = GetGameInstance()->GetSubsystem<UGardenSubsystem>();
	if (!Viewport || !Garden)
	{
		return;
	}

	AArenaActor* Arena = GetWorld()->SpawnActor<AArenaActor>();
	const TWeakObjectPtr<AArenaActor> WeakArena = Arena;
	const TWeakObjectPtr<UGardenSubsystem> WeakGarden = Garden;
	const auto ShowInBattle = [WeakGarden](bool bBattleScreen)
	{
		return TAttribute<EVisibility>::CreateLambda([WeakGarden, bBattleScreen]()
		{
			const bool bInBattle = WeakGarden.IsValid() && WeakGarden->GetBattle() != nullptr;
			return bInBattle == bBattleScreen ? EVisibility::Visible : EVisibility::Collapsed;
		});
	};
	Screen = SNew(SOverlay)
		+ SOverlay::Slot()[SNew(SGardenWidget).Garden(WeakGarden).Visibility(ShowInBattle(false))]
		+ SOverlay::Slot()[SNew(SBattleWidget).Garden(WeakGarden).Arena(WeakArena).Visibility(ShowInBattle(true))];
	Viewport->AddViewportWidgetContent(Screen.ToSharedRef());

	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		Player->SetViewTarget(Arena);
		Player->SetShowMouseCursor(true);
		Player->SetInputMode(FInputModeUIOnly());
	}
}

void AGardenGameMode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	if (Viewport && Screen.IsValid())
	{
		Viewport->RemoveViewportWidgetContent(Screen.ToSharedRef());
	}
	Screen.Reset();
	Super::EndPlay(EndPlayReason);
}
