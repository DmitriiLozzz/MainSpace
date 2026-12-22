#include "SBattleWidget.h"

#include "GardenRules.h"
#include "GardenSubsystem.h"
#include "PrototypeUi.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"

namespace
{
	constexpr float CellPixels = 150.f;
	constexpr int32 AbilitySlots = 5;

	FString DescribeUnit(const FBattleUnit& Unit)
	{
		FString Text = FString::Printf(TEXT("%s (%s)\nЗдоровье %d/%d, атака %d, дальность %d, ход %d"),
			*Unit.Name, PlantCatalog::ElementName(Unit.Element), Unit.Health, Unit.MaxHealth, Unit.Attack, Unit.Range, Unit.Move);
		for (const FBattleAbility& Ability : Unit.Abilities)
		{
			const FAbilityInfo& Info = PlantCatalog::Ability(Ability.Id);
			Text += FString::Printf(TEXT("\n- %s: %s"), Info.Name, Info.Description);
		}
		return Text;
	}

	const TCHAR* TileHelp(EBattleTile Tile)
	{
		switch (Tile)
		{
		case EBattleTile::Rock: return TEXT("Камень: не пройти. Рядом с ним земляные растения сильнее");
		case EBattleTile::Swamp: return TEXT("Болото: водные сильнее, земляные слабее, остальные вязнут");
		case EBattleTile::Sun: return TEXT("Солнце: солнечные сильнее, водные и теневые слабее");
		case EBattleTile::Shade: return TEXT("Тень: теневые сильнее, солнечные слабее");
		case EBattleTile::Thorns: return TEXT("Шипы: ранят каждого, кто сюда попал. Толкайте врагов!");
		case EBattleTile::Spores: return TEXT("Споры: отравляют того, кто наступит");
		case EBattleTile::Bomb: return TEXT("Гриб-бомба: взрыв 3x3 от удара или шага");
		case EBattleTile::Seed: return TEXT("Семечко: подберите раньше врагов");
		case EBattleTile::Portal: return TEXT("Портал: войдите и выйдете из второго. Врага можно втолкнуть");
		case EBattleTile::Wormhole: return TEXT("Червоточина: вернёт туда, где боец был два хода назад, с тем же здоровьем. Срабатывает один раз");
		default: return TEXT("");
		}
	}
}

SBattleWidget::SBattleWidget()
	: WhiteBrush(FLinearColor::White)
{
}

void SBattleWidget::Construct(const FArguments& InArgs)
{
	GardenPtr = InArgs._Garden;
	RefreshHighlights();

	const TSharedRef<SVerticalBox> Board = SNew(SVerticalBox);
	for (int32 Row = 0; Row < FBattle::Size; ++Row)
	{
		const TSharedRef<SHorizontalBox> RowBox = SNew(SHorizontalBox);
		for (int32 Column = 0; Column < FBattle::Size; ++Column)
		{
			RowBox->AddSlot().AutoWidth()[MakeCell(Row * FBattle::Size + Column)];
		}
		Board->AddSlot().AutoHeight()[RowBox];
	}

	ChildSlot
	[
		SNew(SBorder)
		.BorderImage(&WhiteBrush)
		.BorderBackgroundColor(FLinearColor(0.012f, 0.012f, 0.02f))
		.Padding(FMargin(12.f, 40.f, 12.f, 12.f))
		[
			SNew(SScrollBox)
			+ SScrollBox::Slot()
			[
				SNew(SWrapBox).UseAllottedSize(true)
				+ SWrapBox::Slot().Padding(8.f)[Board]
				+ SWrapBox::Slot().Padding(8.f)[MakePanel()]
			]
		]
	];
}

void SBattleWidget::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	if (UGardenSubsystem* Garden = GardenPtr.Get())
	{
		Garden->TickBattle(InDeltaTime);
	}
	RefreshHighlights();
}

const FBattle* SBattleWidget::GetBattle() const
{
	const UGardenSubsystem* Garden = GardenPtr.Get();
	return Garden ? Garden->GetBattle() : nullptr;
}

const FBattleUnit* SBattleWidget::GetUnit(int32 Cell) const
{
	const FBattle* Battle = GetBattle();
	const int32 Index = Battle ? Battle->UnitAt(Cell) : INDEX_NONE;
	return Index != INDEX_NONE ? &Battle->Units[Index] : nullptr;
}

const FBattleUnit* SBattleWidget::GetSelected() const
{
	const FBattle* Battle = GetBattle();
	return Battle && Battle->Units.IsValidIndex(Battle->Selected) ? &Battle->Units[Battle->Selected] : nullptr;
}

void SBattleWidget::RefreshHighlights()
{
	Highlights.Init(EHighlight::None, FBattle::CellCount);
	Previews.Init(0, FBattle::CellCount);

	const FBattle* Battle = GetBattle();
	const FBattleUnit* Unit = GetSelected();
	if (!Unit || Battle->Phase != EBattlePhase::Player)
	{
		return;
	}
	const TArray<int32> Cost = Battle->Reach(Battle->Selected);
	for (int32 Cell = 0; Cell < FBattle::CellCount; ++Cell)
	{
		if (Battle->IsValidTarget(Battle->Selected, Unit->Cell, Battle->SelectedAbility, Cell))
		{
			Highlights[Cell] = EHighlight::Target;
			const int32 Target = Battle->UnitAt(Cell);
			if (Target != INDEX_NONE && !Battle->Units[Target].bPlayer)
			{
				Previews[Cell] = Battle->PreviewDamage(Battle->Selected, Unit->Cell, Battle->SelectedAbility, Target);
			}
		}
		else if (Battle->SelectedAbility == INDEX_NONE && Cost[Cell] > 0)
		{
			Highlights[Cell] = EHighlight::Reachable;
		}
	}
	if (Highlights[Unit->Cell] == EHighlight::None)
	{
		Highlights[Unit->Cell] = EHighlight::Selected;
	}
}

FLinearColor SBattleWidget::FrameColor(int32 Cell) const
{
	switch (Highlights[Cell])
	{
	case EHighlight::Reachable: return FLinearColor(0.1f, 0.6f, 1.f);
	case EHighlight::Target: return FLinearColor(1.f, 0.1f, 0.05f);
	case EHighlight::Selected: return FLinearColor(1.f, 0.9f, 0.1f);
	default: return FLinearColor(0.012f, 0.012f, 0.02f);
	}
}

FLinearColor SBattleWidget::CellColor(int32 Cell) const
{
	const FBattle* Battle = GetBattle();
	if (!Battle)
	{
		return FLinearColor::Black;
	}
	if (Battle->Cells[Cell].bMarked)
	{
		return FLinearColor(0.7f, 0.2f, 0.f);
	}
	if (const FBattleUnit* Unit = GetUnit(Cell))
	{
		if (Unit->bPlayer)
		{
			const bool bDone = Unit->bMoved && Unit->bActed;
			return bDone ? FLinearColor(0.02f, 0.09f, 0.03f) : FLinearColor(0.02f, 0.28f, 0.06f);
		}
		return Unit->Boss != EBossKind::None ? FLinearColor(0.4f, 0.f, 0.2f) : FLinearColor(0.28f, 0.03f, 0.03f);
	}
	switch (Battle->Cells[Cell].Tile)
	{
	case EBattleTile::Rock: return FLinearColor(0.2f, 0.2f, 0.22f);
	case EBattleTile::Swamp: return FLinearColor(0.02f, 0.13f, 0.17f);
	case EBattleTile::Sun: return FLinearColor(0.38f, 0.27f, 0.03f);
	case EBattleTile::Shade: return FLinearColor(0.05f, 0.03f, 0.13f);
	case EBattleTile::Thorns: return FLinearColor(0.3f, 0.07f, 0.02f);
	case EBattleTile::Spores: return FLinearColor(0.18f, 0.22f, 0.02f);
	case EBattleTile::Bomb: return FLinearColor(0.5f, 0.05f, 0.05f);
	case EBattleTile::Seed: return FLinearColor(0.1f, 0.4f, 0.25f);
	case EBattleTile::Portal: return FLinearColor(0.f, 0.3f, 0.6f);
	case EBattleTile::Wormhole: return FLinearColor(0.35f, 0.02f, 0.5f);
	default: return FLinearColor(0.06f, 0.05f, 0.035f);
	}
}

FString SBattleWidget::CellText(int32 Cell) const
{
	const FBattle* Battle = GetBattle();
	if (!Battle)
	{
		return FString();
	}
	const EBattleTile Tile = Battle->Cells[Cell].Tile;
	const FBattleUnit* Unit = GetUnit(Cell);
	if (!Unit)
	{
		return FBattle::TileName(Tile);
	}
	FString Text = FString::Printf(TEXT("%s\n%d/%d"), *Unit->Name, Unit->Health, Unit->MaxHealth);
	if (Unit->Shield > 0)
	{
		Text += FString::Printf(TEXT(" щит %d"), Unit->Shield);
	}
	if (Unit->Poison > 0)
	{
		Text += TEXT(" яд");
	}
	if (Unit->Sleep > 0)
	{
		Text += TEXT(" сон");
	}
	if (Unit->Root > 0)
	{
		Text += TEXT(" корни");
	}
	if (Tile != EBattleTile::Ground)
	{
		Text += TEXT("\n");
		Text += FBattle::TileName(Tile);
	}
	return Text;
}

FString SBattleWidget::PopupText(int32 Cell) const
{
	const FBattle* Battle = GetBattle();
	if (!Battle)
	{
		return FString();
	}
	if (Battle->Cells[Cell].PopupTime > 0.f)
	{
		return Battle->Cells[Cell].Popup;
	}
	return Previews[Cell] > 0 ? FString::Printf(TEXT("(-%d)"), Previews[Cell]) : FString();
}

FString SBattleWidget::InspectText() const
{
	const FBattle* Battle = GetBattle();
	if (!Battle)
	{
		return FString();
	}
	if (const FBattleUnit* Unit = GetUnit(InspectedCell))
	{
		return DescribeUnit(*Unit);
	}
	return Battle->Cells.IsValidIndex(InspectedCell) ? TileHelp(Battle->Cells[InspectedCell].Tile) : TEXT("Нажмите на своё растение (зелёное)");
}

FString SBattleWidget::ResultText() const
{
	const FBattle* Battle = GetBattle();
	if (!Battle || !Battle->IsOver())
	{
		return FString();
	}
	if (Battle->Phase == EBattlePhase::Lost)
	{
		return TEXT("Поражение. Подлатайте отряд и возвращайтесь");
	}
	if (!Battle->Pods.IsValidIndex(Battle->ChosenPod))
	{
		return TEXT("ПОБЕДА! Откройте один кокон");
	}
	return FString::Printf(TEXT("%s СЕМЕЧКО!"), GardenRules::RarityName(Battle->Pods[Battle->ChosenPod].MinRarity));
}

TSharedRef<SWidget> SBattleWidget::MakeCell(int32 Cell)
{
	return SNew(SBox)
		.WidthOverride(CellPixels)
		.HeightOverride(CellPixels)
		[
			SNew(SBorder)
			.BorderImage(&WhiteBrush)
			.BorderBackgroundColor_Lambda([this, Cell]() { return FSlateColor(FrameColor(Cell)); })
			.Padding(FMargin(5.f))
			.OnMouseButtonDown_Lambda([this, Cell](const FGeometry&, const FPointerEvent&)
			{
				InspectedCell = Cell;
				if (UGardenSubsystem* Garden = GardenPtr.Get())
				{
					Garden->BattleAction([Cell](FBattle& Battle) { Battle.Click(Cell); });
				}
				return FReply::Handled();
			})
			[
				SNew(SBorder)
				.BorderImage(&WhiteBrush)
				.BorderBackgroundColor_Lambda([this, Cell]() { return FSlateColor(CellColor(Cell)); })
				.Padding(FMargin(5.f))
				[
					SNew(SOverlay)
					+ SOverlay::Slot()
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(SBox).HeightOverride(12.f)
							.Visibility_Lambda([this, Cell]() { return GetUnit(Cell) ? EVisibility::Visible : EVisibility::Collapsed; })
							[
								SNew(SProgressBar)
								.FillColorAndOpacity(FLinearColor(0.2f, 0.9f, 0.2f))
								.Percent_Lambda([this, Cell]() -> TOptional<float>
								{
									const FBattleUnit* Unit = GetUnit(Cell);
									return Unit ? static_cast<float>(Unit->Health) / static_cast<float>(Unit->MaxHealth) : 0.f;
								})
							]
						]
						+ SVerticalBox::Slot().AutoHeight()
						[
							PrototypeUi::Text(TAttribute<FText>::CreateLambda([this, Cell]() { return FText::FromString(CellText(Cell)); }), 13)
						]
					]
					+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Bottom)
					[
						PrototypeUi::Text(TAttribute<FText>::CreateLambda([this, Cell]() { return FText::FromString(PopupText(Cell)); }), 26,
							FSlateColor(FLinearColor(1.f, 0.85f, 0.1f)))
					]
				]
			]
		];
}

TSharedRef<SWidget> SBattleWidget::MakeAbility(int32 Slot)
{
	const TAttribute<FText> Label = TAttribute<FText>::CreateLambda([this, Slot]()
	{
		const FBattle* Battle = GetBattle();
		const FBattleUnit* Unit = GetSelected();
		if (!Unit || !Unit->Abilities.IsValidIndex(Slot))
		{
			return FText::GetEmpty();
		}
		const FBattleAbility& Ability = Unit->Abilities[Slot];
		const FAbilityInfo& Info = PlantCatalog::Ability(Ability.Id);
		FString Text = Battle->SelectedAbility == Slot ? TEXT("> ") : TEXT("");
		Text += Info.Name;
		if (Info.Target == EAbilityTarget::Passive)
		{
			Text += TEXT(" (всегда действует)");
		}
		else if (Ability.Cooldown > 0)
		{
			Text += FString::Printf(TEXT(" (ещё ходов: %d)"), Ability.Cooldown);
		}
		return FText::FromString(Text);
	});
	const TAttribute<bool> Enabled = TAttribute<bool>::CreateLambda([this, Slot]()
	{
		const FBattleUnit* Unit = GetSelected();
		return Unit && !Unit->bActed && Unit->Abilities.IsValidIndex(Slot) && Unit->Abilities[Slot].Cooldown == 0
			&& PlantCatalog::Ability(Unit->Abilities[Slot].Id).Target != EAbilityTarget::Passive;
	});

	return SNew(SBox)
		.Visibility_Lambda([this, Slot]()
		{
			const FBattleUnit* Unit = GetSelected();
			return Unit && Unit->Abilities.IsValidIndex(Slot) ? EVisibility::Visible : EVisibility::Collapsed;
		})
		[
			PrototypeUi::Button(Label, Enabled, [this, Slot]()
			{
				if (UGardenSubsystem* Garden = GardenPtr.Get())
				{
					Garden->BattleAction([Slot](FBattle& Battle) { Battle.SelectAbility(Slot); });
				}
			})
		];
}

TSharedRef<SWidget> SBattleWidget::MakePod(int32 Pod)
{
	const TAttribute<FText> Label = TAttribute<FText>::CreateLambda([this, Pod]()
	{
		const FBattle* Battle = GetBattle();
		if (!Battle || Battle->ChosenPod == INDEX_NONE || !Battle->Pods.IsValidIndex(Pod))
		{
			return FText::FromString(TEXT("???"));
		}
		return FText::FromString(GardenRules::RarityName(Battle->Pods[Pod].MinRarity));
	});
	const TAttribute<bool> Enabled = TAttribute<bool>::CreateLambda([this]()
	{
		const FBattle* Battle = GetBattle();
		return Battle && Battle->ChosenPod == INDEX_NONE;
	});
	return PrototypeUi::Button(Label, Enabled, [this, Pod]()
	{
		if (UGardenSubsystem* Garden = GardenPtr.Get())
		{
			Garden->OpenPod(Pod);
		}
	});
}

TSharedRef<SWidget> SBattleWidget::MakePanel()
{
	const auto Label = [](const TCHAR* Text)
	{
		return TAttribute<FText>(FText::FromString(Text));
	};
	const auto Dynamic = [this](FString (SBattleWidget::* Getter)() const)
	{
		return TAttribute<FText>::CreateLambda([this, Getter]() { return FText::FromString((this->*Getter)()); });
	};
	const TAttribute<FText> Title = TAttribute<FText>::CreateLambda([this]()
	{
		const FBattle* Battle = GetBattle();
		return Battle
			? FText::FromString(FString::Printf(TEXT("Бой %d: %s%s\nМонеты: %d. Ход %d. %s"), Battle->Stage, FBattle::BiomeName(Battle->Stage),
				FBattle::HasLinkedEdges(Battle->Stage) ? TEXT(" (левый и правый края связаны)") : TEXT(""), Battle->Coins, Battle->Turn,
				Battle->Phase == EBattlePhase::Enemy ? TEXT("Ходят враги...") : TEXT("Ваш ход")))
			: FText::GetEmpty();
	});
	const TAttribute<FText> LogText = TAttribute<FText>::CreateLambda([this]()
	{
		FString Text;
		if (const FBattle* Battle = GetBattle())
		{
			for (const FString& Line : Battle->Log)
			{
				Text += Line;
				Text += TEXT("\n");
			}
		}
		return FText::FromString(Text);
	});
	const TAttribute<bool> PlayerTurn = TAttribute<bool>::CreateLambda([this]()
	{
		const FBattle* Battle = GetBattle();
		return Battle && Battle->Phase == EBattlePhase::Player;
	});
	const TAttribute<FSlateColor> ResultColor = TAttribute<FSlateColor>::CreateLambda([this]()
	{
		const FBattle* Battle = GetBattle();
		return FSlateColor(Battle && Battle->Pods.IsValidIndex(Battle->ChosenPod)
			? PrototypeUi::RarityTextColor(Battle->Pods[Battle->ChosenPod].MinRarity)
			: FLinearColor::White);
	});
	const auto ShowWhen = [this](TFunction<bool(const FBattle&)> Condition)
	{
		return TAttribute<EVisibility>::CreateLambda([this, Condition]()
		{
			const FBattle* Battle = GetBattle();
			return Battle && Condition(*Battle) ? EVisibility::Visible : EVisibility::Collapsed;
		});
	};

	const TSharedRef<SVerticalBox> AbilityBox = SNew(SVerticalBox);
	for (int32 Slot = 0; Slot < AbilitySlots; ++Slot)
	{
		AbilityBox->AddSlot().AutoHeight().Padding(0.f, 3.f)[MakeAbility(Slot)];
	}
	const TSharedRef<SWrapBox> PodBox = SNew(SWrapBox).UseAllottedSize(true);
	for (int32 Pod = 0; Pod < 3; ++Pod)
	{
		PodBox->AddSlot().Padding(6.f)[MakePod(Pod)];
	}

	const TSharedRef<SWidget> FightControls =
		SNew(SVerticalBox)
		.Visibility(ShowWhen([](const FBattle& Battle) { return !Battle.IsOver(); }))
		+ SVerticalBox::Slot().AutoHeight()[AbilityBox]
		+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 10.f)
		[
			SNew(SWrapBox).UseAllottedSize(true)
			+ SWrapBox::Slot().Padding(4.f)
			[
				PrototypeUi::Button(Label(TEXT("ЗАКОНЧИТЬ ХОД")), PlayerTurn, [this]()
				{
					if (UGardenSubsystem* Garden = GardenPtr.Get())
					{
						Garden->BattleAction([](FBattle& Battle) { Battle.EndTurn(); });
					}
				})
			]
			+ SWrapBox::Slot().Padding(4.f)
			[
				PrototypeUi::Button(Label(TEXT("Сбежать")), PlayerTurn, [this]()
				{
					if (UGardenSubsystem* Garden = GardenPtr.Get())
					{
						Garden->BattleAction([](FBattle& Battle) { Battle.Retreat(); });
					}
				})
			]
		];

	const TSharedRef<SWidget> ResultControls =
		SNew(SVerticalBox)
		.Visibility(ShowWhen([](const FBattle& Battle) { return Battle.IsOver(); }))
		+ SVerticalBox::Slot().AutoHeight()[PrototypeUi::Text(Dynamic(&SBattleWidget::ResultText), 34, ResultColor)]
		+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 10.f)
		[
			SNew(SBox)
			.Visibility(ShowWhen([](const FBattle& Battle) { return Battle.Phase == EBattlePhase::Won; }))
			[PodBox]
		]
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SBox)
			.Visibility(ShowWhen([](const FBattle& Battle) { return Battle.Phase == EBattlePhase::Lost || Battle.ChosenPod != INDEX_NONE; }))
			[
				PrototypeUi::Button(Label(TEXT("В КАЮТУ")), true, [this]()
				{
					if (UGardenSubsystem* Garden = GardenPtr.Get())
					{
						InspectedCell = INDEX_NONE;
						Garden->CloseBattle();
					}
				})
			]
		];

	return SNew(SBox)
		.WidthOverride(880.f)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[PrototypeUi::Text(Title, 26)]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)[ResultControls]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)[FightControls]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)[PrototypeUi::Text(Dynamic(&SBattleWidget::InspectText), 18)]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)
			[
				PrototypeUi::Text(LogText, 16, FSlateColor(FLinearColor(0.6f, 0.6f, 0.6f)))
			]
		];
}
