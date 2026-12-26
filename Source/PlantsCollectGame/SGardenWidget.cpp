#include "SGardenWidget.h"

#include "GardenRules.h"
#include "GardenSubsystem.h"
#include "PrototypeUi.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"

SGardenWidget::SGardenWidget()
	: WhiteBrush(FLinearColor::White)
{
}

void SGardenWidget::Construct(const FArguments& InArgs)
{
	GardenPtr = InArgs._Garden;

	const TSharedRef<SWrapBox> PotBox = SNew(SWrapBox).UseAllottedSize(true);
	for (int32 Pot = 0; Pot < GardenRules::PotCount; ++Pot)
	{
		PotBox->AddSlot().Padding(8.f)[MakePot(Pot)];
	}

	const TAttribute<FText> BeeText = TAttribute<FText>::CreateLambda([this]()
	{
		const UGardenSubsystem* Garden = GardenPtr.Get();
		if (!Garden)
		{
			return FText::GetEmpty();
		}
		const int32 BeeMinutes = FMath::CeilToInt32(Garden->GetState().BeeCooldown / 60.f);
		const FString Bee = BeeMinutes > 0
			? FString::Printf(TEXT("спит ещё %d ч %d мин"), BeeMinutes / 60, BeeMinutes % 60)
			: FString(TEXT("можно будить!"));
		return FText::FromString(FString::Printf(TEXT("Пчёлка: %s"), *Bee));
	});

	const TAttribute<FText> VacationText = TAttribute<FText>::CreateLambda([this]()
	{
		const UGardenSubsystem* Garden = GardenPtr.Get();
		const bool bVacation = Garden && Garden->GetState().bVacation;
		return FText::FromString(bVacation ? TEXT("Вернуться из отпуска") : TEXT("Уехать в отпуск"));
	});

	const auto ShowTab = [this](bool bForHerbarium)
	{
		return TAttribute<EVisibility>::CreateLambda([this, bForHerbarium]()
		{
			return bHerbarium == bForHerbarium ? EVisibility::Visible : EVisibility::Collapsed;
		});
	};
	const TAttribute<FText> PotsText = TAttribute<FText>::CreateLambda([this]()
	{
		return FText::FromString(!bHerbarium && ShownPot != INDEX_NONE ? TEXT("Все горшки") : TEXT("Горшки"));
	});
	const TAttribute<bool> CanShowPots = TAttribute<bool>::CreateLambda([this]() { return bHerbarium || ShownPot != INDEX_NONE; });
	const TAttribute<bool> CanShowHerbarium = TAttribute<bool>::CreateLambda([this]() { return !bHerbarium; });

	const TSharedRef<SWidget> TimeButtons =
		SNew(SWrapBox).UseAllottedSize(true)
		+ SWrapBox::Slot().Padding(6.f)
		[
			MakeButton(VacationText, true, [](FGardenState& State, FRandomStream&)
			{
				State.bVacation = !State.bVacation;
				return FString(State.bVacation ? TEXT("Отпуск: сад замер и ждёт вас") : TEXT("Сад снова растёт"));
			})
		]
		+ SWrapBox::Slot().Padding(6.f)[MakeSkipButton(TEXT("Тест: +3 часа"), 3.f)]
		+ SWrapBox::Slot().Padding(6.f)[MakeSkipButton(TEXT("Тест: +1 день"), 24.f)];

	ChildSlot
	[
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SWrapBox).UseAllottedSize(true)
			+ SWrapBox::Slot().Padding(6.f)[PrototypeUi::Button(PotsText, CanShowPots, [this]() { ShowPot(INDEX_NONE); })]
			+ SWrapBox::Slot().Padding(6.f)[PrototypeUi::Button(FText::FromString(TEXT("Гербарий")), CanShowHerbarium, [this]() { ShowHerbarium(); })]
		]
		+ SVerticalBox::Slot().FillHeight(1.f)
		[
			SAssignNew(Scroll, SScrollBox)
			+ SScrollBox::Slot()
			[
				SNew(SVerticalBox)
				.Visibility(ShowTab(false))
				+ SVerticalBox::Slot().AutoHeight().Padding(8.f)[PrototypeUi::Text(BeeText, 22)]
				+ SVerticalBox::Slot().AutoHeight()[PotBox]
				+ SVerticalBox::Slot().AutoHeight().Padding(2.f, 16.f)[TimeButtons]
			]
			+ SScrollBox::Slot().Padding(8.f)
			[
				SAssignNew(HerbariumBox, SVerticalBox)
				.Visibility(ShowTab(true))
			]
		]
	];

	RebuildHerbarium();
}

void SGardenWidget::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	RebuildHerbarium();
}

const FGardenPlant* SGardenWidget::GetPlant(int32 Pot) const
{
	const UGardenSubsystem* Garden = GardenPtr.Get();
	if (!Garden || !Garden->GetState().Pots.IsValidIndex(Pot))
	{
		return nullptr;
	}
	const FGardenPlant& Plant = Garden->GetState().Pots[Pot];
	return Plant.bOccupied ? &Plant : nullptr;
}

void SGardenWidget::ShowPot(int32 Pot)
{
	ShownPot = Pot;
	bHerbarium = false;
	Scroll->ScrollToStart();
}

void SGardenWidget::ShowHerbarium()
{
	bHerbarium = true;
	Scroll->ScrollToStart();
}

TSharedRef<SWidget> SGardenWidget::MakeCommand(TAttribute<FText> Label, TAttribute<bool> Enabled, TFunction<void(UGardenSubsystem&)> Command) const
{
	return PrototypeUi::Command(GardenPtr, Label, Enabled, Command);
}

TSharedRef<SWidget> SGardenWidget::MakeButton(TAttribute<FText> Label, TAttribute<bool> Enabled, PrototypeUi::FGardenAction Action) const
{
	return PrototypeUi::Action(GardenPtr, Label, Enabled, Action);
}

TSharedRef<SWidget> SGardenWidget::MakeSkipButton(const FString& Label, float Hours) const
{
	return MakeCommand(FText::FromString(Label), true, [Hours](UGardenSubsystem& Garden) { Garden.SkipHours(Hours); });
}

TSharedRef<SWidget> SGardenWidget::MakeBar(const FString& Label, FLinearColor Color, int32 Pot, float FGardenPlant::* Stat) const
{
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(130.f)[PrototypeUi::Text(FText::FromString(Label), 16)]
		]
		+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
		[
			SNew(SBox).HeightOverride(16.f)
			[
				SNew(SProgressBar)
				.FillColorAndOpacity(Color)
				.Percent_Lambda([this, Pot, Stat]() -> TOptional<float>
				{
					const FGardenPlant* Plant = GetPlant(Pot);
					return Plant ? Plant->*Stat / 100.f : 0.f;
				})
			]
		];
}

TSharedRef<SWidget> SGardenWidget::MakePot(int32 Pot) const
{
	const auto PlantText = [this, Pot](TFunction<FString(const FGardenPlant&)> Format)
	{
		return TAttribute<FText>::CreateLambda([this, Pot, Format]()
		{
			const FGardenPlant* Plant = GetPlant(Pot);
			return Plant ? FText::FromString(Format(*Plant)) : FText::GetEmpty();
		});
	};
	const auto PlantCheck = [this, Pot](TFunction<bool(const FGardenPlant&)> Check)
	{
		return TAttribute<bool>::CreateLambda([this, Pot, Check]()
		{
			const FGardenPlant* Plant = GetPlant(Pot);
			return Plant && Check(*Plant);
		});
	};
	const auto Label = [](const TCHAR* Text)
	{
		return TAttribute<FText>(FText::FromString(Text));
	};
	const TAttribute<bool> HasSeed = TAttribute<bool>::CreateLambda([this]()
	{
		const UGardenSubsystem* Garden = GardenPtr.Get();
		return Garden && Garden->GetState().Seeds.Num() > 0;
	});
	const TAttribute<bool> BeeReady = TAttribute<bool>::CreateLambda([this]()
	{
		const UGardenSubsystem* Garden = GardenPtr.Get();
		return Garden && Garden->GetState().BeeCooldown <= 0.f;
	});

	const TAttribute<FText> SquadText = TAttribute<FText>::CreateLambda([this, Pot]()
	{
		const UGardenSubsystem* Garden = GardenPtr.Get();
		return FText::FromString(Garden && Garden->IsInSquad(Pot) ? TEXT("[В ОТРЯДЕ] убрать") : TEXT("В отряд"));
	});

	const TSharedRef<SWidget> EmptyPot =
		SNew(SVerticalBox)
		.Visibility_Lambda([this, Pot]() { return GetPlant(Pot) ? EVisibility::Collapsed : EVisibility::Visible; })
		+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)[PrototypeUi::Text(Label(TEXT("Пустой горшок")), 22)]
		+ SVerticalBox::Slot().AutoHeight()
		[
			MakeButton(Label(TEXT("Посадить семечко")), HasSeed,
				[Pot](FGardenState& State, FRandomStream& Random) { return GardenRules::PlantSeed(State, Pot, Random); })
		];

	const TSharedRef<SWidget> Actions =
		SNew(SWrapBox).UseAllottedSize(true)
		+ SWrapBox::Slot().Padding(4.f)
		[
			MakeButton(Label(TEXT("Полить")), PlantCheck([](const FGardenPlant& Plant) { return Plant.Water < 95.f; }),
				[Pot](FGardenState& State, FRandomStream&) { return GardenRules::Water(State, Pot); })
		]
		+ SWrapBox::Slot().Padding(4.f)
		[
			MakeButton(Label(TEXT("Пчёлка")), BeeReady,
				[Pot](FGardenState& State, FRandomStream&) { return GardenRules::Pollinate(State, Pot); })
		]
		+ SWrapBox::Slot().Padding(4.f)
		[
			MakeButton(Label(TEXT("Убрать тлю")), PlantCheck([](const FGardenPlant& Plant) { return Plant.bAphids; }),
				[Pot](FGardenState& State, FRandomStream&) { return GardenRules::RemoveAphids(State, Pot); })
		]
		+ SWrapBox::Slot().Padding(4.f)
		[
			MakeButton(Label(TEXT("Подлечить")), PlantCheck([](const FGardenPlant& Plant) { return Plant.bNeedsCare; }),
				[Pot](FGardenState& State, FRandomStream&) { return GardenRules::Tend(State, Pot); })
		]
		+ SWrapBox::Slot().Padding(4.f)
		[
			MakeCommand(SquadText, PlantCheck([](const FGardenPlant& Plant) { return GardenRules::CanFight(Plant); }),
				[Pot](UGardenSubsystem& Garden) { Garden.ToggleSquad(Pot); })
		]
		+ SWrapBox::Slot().Padding(4.f)
		[
			MakeButton(Label(TEXT("В гербарий")), true,
				[Pot](FGardenState& State, FRandomStream&) { return GardenRules::Release(State, Pot); })
		];

	const TSharedRef<SWidget> Card =
		SNew(SVerticalBox)
		.Visibility_Lambda([this, Pot]() { return GetPlant(Pot) ? EVisibility::Visible : EVisibility::Collapsed; })
		+ SVerticalBox::Slot().AutoHeight()
		[
			PrototypeUi::Text(PlantText([](const FGardenPlant& Plant)
			{
				return FString::Printf(TEXT("%s   сила %d"), *GardenRules::Name(Plant), FMath::RoundToInt32(GardenRules::Power(Plant)));
			}), 24)
		]
		+ SVerticalBox::Slot().AutoHeight()[PrototypeUi::Text(PlantText([](const FGardenPlant& Plant) { return GardenRules::Status(Plant); }), 20)]
		+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f)[PrototypeUi::Text(PlantText([](const FGardenPlant& Plant) { return GardenRules::Describe(Plant); }), 16)]
		+ SVerticalBox::Slot().AutoHeight()[MakeBar(TEXT("Вода"), FLinearColor(0.1f, 0.4f, 1.f), Pot, &FGardenPlant::Water)]
		+ SVerticalBox::Slot().AutoHeight()[MakeBar(TEXT("Здоровье"), FLinearColor(0.9f, 0.15f, 0.15f), Pot, &FGardenPlant::Vitality)]
		+ SVerticalBox::Slot().AutoHeight()[MakeBar(TEXT("Бодрость"), FLinearColor(1.f, 0.7f, 0.1f), Pot, &FGardenPlant::Energy)]
		+ SVerticalBox::Slot().AutoHeight()[MakeBar(TEXT("Рост"), FLinearColor(0.2f, 0.8f, 0.2f), Pot, &FGardenPlant::Growth)]
		+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f)[Actions];

	// A single card takes the whole window.
	const TAttribute<FOptionalSize> CardWidth = TAttribute<FOptionalSize>::CreateLambda([this]()
	{
		return FOptionalSize(ShownPot == INDEX_NONE ? 500.f : 1016.f);
	});

	return SNew(SBox)
		.WidthOverride(CardWidth)
		.MinDesiredHeight(200.f)
		.Visibility_Lambda([this, Pot]() { return ShownPot == INDEX_NONE || ShownPot == Pot ? EVisibility::Visible : EVisibility::Collapsed; })
		[
			SNew(SBorder)
			.BorderImage(&WhiteBrush)
			.BorderBackgroundColor_Lambda([this, Pot]()
			{
				const FGardenPlant* Plant = GetPlant(Pot);
				return FSlateColor(Plant ? PrototypeUi::RarityColor(Plant->Rarity) : FLinearColor(0.04f, 0.03f, 0.02f));
			})
			.Padding(FMargin(16.f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[EmptyPot]
				+ SVerticalBox::Slot().AutoHeight()[Card]
			]
		];
}

void SGardenWidget::RebuildHerbarium()
{
	const UGardenSubsystem* Garden = GardenPtr.Get();
	if (!Garden || !HerbariumBox.IsValid())
	{
		return;
	}

	// Rebuild only on change, otherwise buttons would vanish in the middle of a click.
	const FGardenState& Current = Garden->GetState();
	FString Key = FString::Printf(TEXT("%d;"), Current.Herbarium.Num());
	for (const FHerbariumEntry& Entry : Current.Herbarium)
	{
		Key += FString::Printf(TEXT("%d,%d,%d;"), Entry.Plant.Species, Entry.AdsWatched, Entry.bSeedTaken ? 1 : 0);
	}
	if (Key == HerbariumKey)
	{
		return;
	}
	HerbariumKey = Key;

	HerbariumBox->ClearChildren();
	HerbariumBox->AddSlot().AutoHeight()
	[
		PrototypeUi::Text(FText::FromString(FString::Printf(TEXT("Гербарий: %d"), Current.Herbarium.Num())), 26)
	];

	for (int32 Index = Current.Herbarium.Num() - 1; Index >= 0; --Index)
	{
		const FHerbariumEntry& Entry = Current.Herbarium[Index];
		const bool bAvailable = !Entry.bSeedTaken;
		const FText Title = FText::FromString(GardenRules::Name(Entry.Plant) + TEXT("\n") + GardenRules::Describe(Entry.Plant));
		const FText AdText = FText::FromString(FString::Printf(TEXT("Оживить: реклама %d/%d"), Entry.AdsWatched, GardenRules::AdsToRevive(Entry.Plant)));
		const TAttribute<bool> CanRevive = TAttribute<bool>::CreateLambda([this, bAvailable]()
		{
			const UGardenSubsystem* Owner = GardenPtr.Get();
			return bAvailable && Owner && GardenRules::HasFreePot(Owner->GetState());
		});

		HerbariumBox->AddSlot().AutoHeight().Padding(0.f, 8.f)
		[
			SNew(SBorder)
			.BorderImage(&WhiteBrush)
			.BorderBackgroundColor(PrototypeUi::RarityColor(Entry.Plant.Rarity))
			.Padding(FMargin(16.f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[PrototypeUi::Text(Title, 18)]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SWrapBox).UseAllottedSize(true)
					+ SWrapBox::Slot().Padding(4.f)
					[
						MakeButton(AdText, CanRevive,
							[Index](FGardenState& State, FRandomStream&) { return GardenRules::WatchAd(State, Index); })
					]
					+ SWrapBox::Slot().Padding(4.f)
					[
						MakeButton(FText::FromString(TEXT("Взять семечко")), bAvailable,
							[Index](FGardenState& State, FRandomStream& Random) { return GardenRules::TakeSeed(State, Index, Random); })
					]
				]
			]
		];
	}
}
