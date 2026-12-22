#include "GardenGameMode.h"

#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GardenSubsystem.h"
#include "SGardenWidget.h"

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

	Screen = SNew(SGardenWidget).Garden(TWeakObjectPtr<UGardenSubsystem>(Garden));
	Viewport->AddViewportWidgetContent(Screen.ToSharedRef());

	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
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
