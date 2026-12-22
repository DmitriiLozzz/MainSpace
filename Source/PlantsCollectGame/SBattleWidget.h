#pragma once

#include "CoreMinimal.h"
#include "Battle.h"
#include "Brushes/SlateColorBrush.h"
#include "UObject/WeakObjectPtr.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SCompoundWidget.h"

class AArenaActor;
class UGardenSubsystem;

/** Battle interface over the 3D arena: the panel is on the right, or at the bottom of a portrait phone. */
class SBattleWidget : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SBattleWidget) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UGardenSubsystem>, Garden)
		SLATE_ARGUMENT(TWeakObjectPtr<AArenaActor>, Arena)
	SLATE_END_ARGS()

	SBattleWidget();
	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;

private:
	const FBattle* GetBattle() const;
	const FBattleUnit* GetUnit(int32 Cell) const;
	const FBattleUnit* GetSelected() const;
	bool IsBusy() const;
	void ClickCell(int32 Cell);
	void AimAtEnemy(int32 Slot);

	/** Unit index of the enemy shown in a slot of the list, or INDEX_NONE. */
	int32 GetListedEnemy(int32 Slot) const;

	TSharedRef<SWidget> MakePanel();
	TSharedRef<SWidget> MakeEnemyList();
	TSharedRef<SWidget> MakeEnemy(int32 Slot);
	TSharedRef<SWidget> MakeAbility(int32 Slot);
	TSharedRef<SWidget> MakePod(int32 Pod);

	FString InspectText() const;
	FString ResultText() const;

	TWeakObjectPtr<UGardenSubsystem> GardenPtr;
	FSlateColorBrush WhiteBrush;
	TWeakObjectPtr<AArenaActor> ArenaPtr;
	bool bLandscape = true;
	int32 InspectedCell = INDEX_NONE;
};
