#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GardenGameMode.generated.h"

class SWidget;

/** Shows the garden and battle screens. */
UCLASS()
class AGardenGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AGardenGameMode();

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	TSharedPtr<SWidget> Screen;
};
