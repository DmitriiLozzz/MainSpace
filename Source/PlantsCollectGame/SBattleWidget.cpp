#include "SBattleWidget.h"

#include "ArenaActor.h"
#include "GardenRules.h"
#include "GardenSubsystem.h"
#include "PrototypeUi.h"
#include "SArenaView.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SOverlay.h"

namespace
{
	constexpr int32 AbilitySlots = 5;
	constexpr int32 EnemySlots = 8;
	constexpr float PanelWidth = 560.f;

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
		case EBattleTile::Portal: return TEXT("Портал: войдите и выйдете из второго. Стоя на портале, можно прыгнуть обратно. Врага можно втолкнуть");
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
	ArenaPtr = InArgs._Arena;

	const auto ShowPanel = [this](bool bForLandscape)
	{
		return TAttribute<EVisibility>::CreateLambda([this, bForLandscape]()
		{
			return bLandscape == bForLandscape ? EVisibility::Visible : EVisibility::Collapsed;
		});
	};
	const auto MakeFrame = [this]()
	{
		return SNew(SBorder)
			.BorderImage(&WhiteBrush)
			.BorderBackgroundColor(FLinearColor(0.012f, 0.012f, 0.03f, 0.85f))
			.Padding(FMargin(16.f))
			[
				SNew(SScrollBox)
				+ SScrollBox::Slot()[MakePanel()]
			];
	};

	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()
		[
			SNew(SArenaView)
			.Arena(ArenaPtr)
			.OnCellClicked(FOnArenaCellClicked::CreateSP(this, &SBattleWidget::ClickCell))
		]
		+ SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Top)
		.Padding(TAttribute<FMargin>::CreateLambda([this]() { return FMargin(8.f, 8.f, bLandscape ? PanelWidth + 8.f : 8.f, 0.f); }))
		[
			MakeEnemyList()
		]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Fill)
		[
			SNew(SBox).WidthOverride(PanelWidth).Visibility(ShowPanel(true))[MakeFrame()]
		]
		+ SOverlay::Slot().HAlign(HAlign_Fill).VAlign(VAlign_Bottom)
		[
			SNew(SBox).HeightOverride(900.f).Visibility(ShowPanel(false))[MakeFrame()]
		]
	];
}

void SBattleWidget::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	bLandscape = AllottedGeometry.GetLocalSize().X >= AllottedGeometry.GetLocalSize().Y;
	if (AArenaActor* Arena = ArenaPtr.Get())
	{
		Arena->SetViewOffset(bLandscape ? FVector2D(0.14, -0.02) : FVector2D(0.0, 0.42));
	}
	UGardenSubsystem* Garden = GardenPtr.Get();
	if (Garden && !IsBusy())
	{
		Garden->TickBattle(InDeltaTime);
	}
}

bool SBattleWidget::IsBusy() const
{
	return ArenaPtr.IsValid() && ArenaPtr->IsBusy();
}

void SBattleWidget::ClickCell(int32 Cell)
{
	if (IsBusy())
	{
		return;
	}
	InspectedCell = Cell;
	if (UGardenSubsystem* Garden = GardenPtr.Get())
	{
		Garden->BattleAction([Cell](FBattle& Battle) { Battle.Click(Cell); });
	}
}

int32 SBattleWidget::GetListedEnemy(int32 Slot) const
{
	const FBattle* Battle = GetBattle();
	if (!Battle || !ArenaPtr.IsValid())
	{
		return INDEX_NONE;
	}
	for (int32 Index = 0; Index < Battle->Units.Num(); ++Index)
	{
		if (!Battle->Units[Index].bPlayer && ArenaPtr->GetShownHealth(Index) > 0 && Slot-- == 0)
		{
			return Index;
		}
	}
	return INDEX_NONE;
}

void SBattleWidget::AimAtEnemy(int32 Slot)
{
	const FBattle* Battle = GetBattle();
	const int32 Enemy = GetListedEnemy(Slot);
	if (Enemy == INDEX_NONE || IsBusy() || Battle->Phase != EBattlePhase::Player)
	{
		return;
	}
	InspectedCell = Battle->Units[Enemy].Cell;
	if (GetSelected())
	{
		ArenaPtr->AimAt(Battle->Selected, Enemy);
	}
}

TSharedRef<SWidget> SBattleWidget::MakeEnemyList()
{
	// Only the buttons catch clicks, the gaps between them belong to the arena.
	const TSharedRef<SWrapBox> List = SNew(SWrapBox).UseAllottedSize(true).Visibility(EVisibility::SelfHitTestInvisible);
	for (int32 Slot = 0; Slot < EnemySlots; ++Slot)
	{
		List->AddSlot().Padding(4.f)[MakeEnemy(Slot)];
	}
	return List;
}

TSharedRef<SWidget> SBattleWidget::MakeEnemy(int32 Slot)
{
	const TAttribute<FText> Label = TAttribute<FText>::CreateLambda([this, Slot]()
	{
		const int32 Enemy = GetListedEnemy(Slot);
		if (Enemy == INDEX_NONE)
		{
			return FText::GetEmpty();
		}
		const FBattleUnit& Unit = GetBattle()->Units[Enemy];
		return FText::FromString(FString::Printf(TEXT("%s%s\n%d/%d"), Unit.Boss != EBossKind::None ? TEXT("БОСС: ") : TEXT(""),
			*Unit.Name, ArenaPtr->GetShownHealth(Enemy), Unit.MaxHealth));
	});

	return SNew(SBox)
		.WidthOverride(230.f)
		.Visibility_Lambda([this, Slot]() { return GetListedEnemy(Slot) != INDEX_NONE ? EVisibility::Visible : EVisibility::Collapsed; })
		[
			SNew(SBorder)
			.BorderImage(&WhiteBrush)
			.BorderBackgroundColor_Lambda([this, Slot]()
			{
				const int32 Enemy = GetListedEnemy(Slot);
				const bool bAimed = Enemy != INDEX_NONE && ArenaPtr->GetAimTarget() == Enemy;
				return FSlateColor(bAimed ? FLinearColor(1.f, 0.75f, 0.1f) : FLinearColor(0.35f, 0.03f, 0.03f));
			})
			.Padding(FMargin(4.f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()
				[
					PrototypeUi::Button(Label, true, [this, Slot]() { AimAtEnemy(Slot); })
				]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SBox).HeightOverride(10.f)
					[
						SNew(SProgressBar)
						.FillColorAndOpacity(FLinearColor(1.f, 0.15f, 0.1f))
						.Percent_Lambda([this, Slot]() -> TOptional<float>
						{
							const int32 Enemy = GetListedEnemy(Slot);
							return Enemy != INDEX_NONE
								? static_cast<float>(ArenaPtr->GetShownHealth(Enemy)) / static_cast<float>(GetBattle()->Units[Enemy].MaxHealth)
								: 0.f;
						})
					]
				]
			]
		];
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
	return Battle->Cells.IsValidIndex(InspectedCell) ? TileHelp(Battle->Cells[InspectedCell].Tile) : TEXT("Нажмите на своё растение (зелёное основание). Арена сама повернётся к нему. Враг из списка сверху встанет с ним в линию");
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
		return Unit && !IsBusy() && !Unit->bActed && Unit->Abilities.IsValidIndex(Slot) && Unit->Abilities[Slot].Cooldown == 0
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
			? FText::FromString(FString::Printf(TEXT("Бой %d: %s, %s\nМонеты: %d. Ход %d. %s"), Battle->Stage, FArena::Name(Battle->Arena.Shape),
				FBattle::BiomeName(Battle->Stage), Battle->Coins, Battle->Turn,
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
		return Battle && Battle->Phase == EBattlePhase::Player && !IsBusy();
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
		.Visibility(ShowWhen([this](const FBattle& Battle) { return Battle.IsOver() && !IsBusy(); }))
		+ SVerticalBox::Slot().AutoHeight()[PrototypeUi::Text(Dynamic(&SBattleWidget::ResultText), 30, ResultColor)]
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
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[PrototypeUi::Text(Title, 22)]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)[ResultControls]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)[FightControls]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)[PrototypeUi::Text(Dynamic(&SBattleWidget::InspectText), 18)]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)
			[
				PrototypeUi::Text(LogText, 16, FSlateColor(FLinearColor(0.6f, 0.6f, 0.6f)))
			]
		];
}
