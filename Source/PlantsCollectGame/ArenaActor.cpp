#include "ArenaActor.h"

#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/HitResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GardenSubsystem.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Math/RotationMatrix.h"
#include "PlantModels.h"
#include "PortModel.h"
#include "PrototypeUi.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr double PrimitiveSize = 100.0;	// Engine primitives are 100 units across.
	constexpr double TurnSpeed = 4.0;
	constexpr double GrowSpeed = 9.0;
	constexpr double FacingSpeed = 12.0;
	constexpr double HeadHeight = 62.0;
	constexpr double NeckHeight = 20.0;	// Heads sway around this point.
	constexpr double TraceLength = 80000.0;

	// A narrow lens from far away looks almost orthographic, yet keeps the usual perspective rendering.
	constexpr double FieldOfView = 12.0;
	constexpr double StarDistance = 60000.0;

	FLinearColor TileColor(EBattleTile Tile)
	{
		switch (Tile)
		{
		case EBattleTile::Rock: return FLinearColor(0.25f, 0.25f, 0.28f);
		case EBattleTile::Swamp: return FLinearColor(0.02f, 0.3f, 0.32f);
		case EBattleTile::Sun: return FLinearColor(0.85f, 0.6f, 0.08f);
		case EBattleTile::Shade: return FLinearColor(0.13f, 0.06f, 0.35f);
		default: return FLinearColor(0.3f, 0.25f, 0.2f);
		}
	}

	FLinearColor PropColor(EBattleTile Tile)
	{
		switch (Tile)
		{
		case EBattleTile::Rock: return FLinearColor(0.4f, 0.4f, 0.45f);
		case EBattleTile::Thorns: return FLinearColor(0.7f, 0.1f, 0.02f);
		case EBattleTile::Spores: return FLinearColor(0.5f, 0.8f, 0.05f);
		case EBattleTile::Bomb: return FLinearColor(1.f, 0.02f, 0.02f);
		case EBattleTile::Seed: return FLinearColor(0.1f, 1.f, 0.5f);
		case EBattleTile::Portal: return FLinearColor(0.f, 0.45f, 1.f);
		case EBattleTile::Wormhole: return FLinearColor(0.6f, 0.02f, 1.f);
		default: return FLinearColor::White;
		}
	}

	/** Size of the prop standing on a cell; zero means there is none. */
	FVector PropScale(EBattleTile Tile)
	{
		switch (Tile)
		{
		case EBattleTile::Rock: return FVector(0.7, 0.7, 0.6);
		case EBattleTile::Thorns: return FVector(0.45, 0.45, 0.5);
		case EBattleTile::Spores: return FVector(0.6, 0.6, 0.2);
		case EBattleTile::Bomb: return FVector(0.45, 0.45, 0.45);
		case EBattleTile::Seed: return FVector(0.22, 0.22, 0.35);
		case EBattleTile::Portal: return FVector(0.95, 0.95, 0.04);
		case EBattleTile::Wormhole: return FVector(0.6, 0.6, 0.6);
		default: return FVector::ZeroVector;
		}
	}

	FLinearColor AbilityColor(int32 Id)
	{
		if (Id == INDEX_NONE)
		{
			return FLinearColor(1.f, 0.95f, 0.7f);
		}
		const FAbilityInfo& Info = PlantCatalog::Ability(Id);
		return Info.bRefresh ? FLinearColor(1.f, 0.8f, 0.1f)
			: Info.Heal > 0.f ? FLinearColor(0.1f, 1.f, 0.3f)
			: Info.Shield > 0.f ? FLinearColor(0.2f, 0.7f, 1.f)
			: Info.Poison > 0 ? FLinearColor(0.5f, 1.f, 0.05f)
			: Info.Sleep > 0 ? FLinearColor(0.6f, 0.3f, 1.f)
			: Info.Root > 0 ? FLinearColor(0.4f, 0.9f, 1.f)
			: Info.Push != 0 ? FLinearColor(0.2f, 0.8f, 0.2f)
			: FLinearColor(1.f, 0.45f, 0.05f);
	}
}

AArenaActor::AArenaActor()
{
	PrimaryActorTick.bCanEverTick = true;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(RootComponent);
	Camera->SetFieldOfView(static_cast<float>(FieldOfView));
	Camera->bConstrainAspectRatio = false;
	// Fixed exposure: the arena hangs in black space.
	Camera->PostProcessSettings.bOverride_AutoExposureMinBrightness = true;
	Camera->PostProcessSettings.bOverride_AutoExposureMaxBrightness = true;
	Camera->PostProcessSettings.AutoExposureMinBrightness = 1.f;
	Camera->PostProcessSettings.AutoExposureMaxBrightness = 1.f;

	// The light follows the camera, so every side of the arena is lit when looked at.
	Light = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Light"));
	Light->SetupAttachment(Camera);
	Light->SetMobility(EComponentMobility::Movable);
	Light->SetRelativeRotation(FRotator(-25.0, 20.0, 0.0));
	Light->SetIntensity(2.2f);
	Light->CastShadows = false;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cone(TEXT("/Engine/BasicShapes/Cone.Cone"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Material(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	// The engine's translucent widget material: unlit, tinted, with opacity.
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Translucent(TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Translucent.Widget3DPassThrough_Translucent"));
	static ConstructorHelpers::FObjectFinder<UTexture> White(TEXT("/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"));
	XRayMaterial = Translucent.Object;
	WhiteTexture = White.Object;
	CubeMesh = Cube.Object;
	SphereMesh = Sphere.Object;
	ConeMesh = Cone.Object;
	CylinderMesh = Cylinder.Object;
	BaseMaterial = Material.Object;
}

void AArenaActor::BeginPlay()
{
	Super::BeginPlay();
	Garden = GetGameInstance()->GetSubsystem<UGardenSubsystem>();
	SetShown(false);
}

void AArenaActor::SetShown(bool bNewShown)
{
	bArenaShown = bNewShown;
	SetActorHiddenInGame(!bArenaShown);
	// Hiding an actor does not turn its lights off.
	Light->SetVisibility(bArenaShown);
}

const FBattle* AArenaActor::GetBattle() const
{
	return Garden.IsValid() ? Garden->GetBattle() : nullptr;
}

FQuat AArenaActor::CellRotation(const FArenaCell& Cell)
{
	return FRotationMatrix::MakeFromZX(Cell.Normal, Cell.Tangent).ToQuat();
}

UStaticMeshComponent* AArenaActor::AddPart(UStaticMesh* Mesh, USceneComponent* Parent, const FTransform& Transform, const FLinearColor& Color, bool bPickable)
{
	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetStaticMesh(Mesh);
	Part->SetMaterial(0, UMaterialInstanceDynamic::Create(BaseMaterial, this));
	Part->SetCastShadow(false);
	Part->SetCollisionEnabled(bPickable ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	Part->SetCollisionResponseToAllChannels(ECR_Block);
	Part->SetupAttachment(Parent);
	Part->SetRelativeTransform(Transform);
	Part->RegisterComponent();
	Paint(Part, Color);
	return Part;
}

void AArenaActor::Paint(UStaticMeshComponent* Part, const FLinearColor& Color, float XRayOpacity)
{
	if (UMaterialInstanceDynamic* Material = Cast<UMaterialInstanceDynamic>(Part->GetMaterial(0)))
	{
		// Each material reads only its own parameter.
		Material->SetVectorParameterValue(TEXT("Color"), Color);
		Material->SetVectorParameterValue(TEXT("TintColorAndOpacity"), FLinearColor(Color.R, Color.G, Color.B, XRayOpacity));
	}
}

void AArenaActor::SetXRay(UStaticMeshComponent* Part, bool bXRay)
{
	UMaterialInstanceDynamic* Material = UMaterialInstanceDynamic::Create(bXRay && XRayMaterial ? XRayMaterial : BaseMaterial, this);
	if (bXRay)
	{
		Material->SetTextureParameterValue(TEXT("SlateUI"), WhiteTexture);
		Material->SetScalarParameterValue(TEXT("OpacityFromTexture"), 0.f);
	}
	Part->SetMaterial(0, Material);
}

bool AArenaActor::IsBetweenCameraAndArena(const FArenaCell& Cell) const
{
	return FVector::DotProduct(Cell.Normal, Camera->GetComponentLocation() - Cell.Position) < 0.0;
}

void AArenaActor::Clear()
{
	for (const TObjectPtr<UStaticMeshComponent>& Part : Tiles)
	{
		Part->DestroyComponent();
	}
	for (const TObjectPtr<UStaticMeshComponent>& Part : Props)
	{
		Part->DestroyComponent();
	}
	for (const TObjectPtr<UStaticMeshComponent>& Part : Scenery)
	{
		Part->DestroyComponent();
	}
	for (const TObjectPtr<USceneComponent>& Group : PortGroups)
	{
		Group->DestroyComponent();
	}
	if (PortPivot)
	{
		PortPivot->DestroyComponent();
		PortPivot = nullptr;
	}
	PortGroups.Empty();
	SceneryMaterials.Empty();
	SceneryColors.Empty();
	Excitement = 0.0;
	for (const FArenaUnitVisual& Visual : Visuals)
	{
		for (const TObjectPtr<UStaticMeshComponent>& Part : Visual.Parts)
		{
			Part->DestroyComponent();
		}
		Visual.Body->DestroyComponent();
		Visual.HeadPivot->DestroyComponent();
		Visual.Pivot->DestroyComponent();
	}
	for (const FArenaEffect& Effect : Effects)
	{
		Effect.Part->DestroyComponent();
	}
	Effects.Empty();
	Floats.Empty();
	Tiles.Empty();
	Props.Empty();
	Scenery.Empty();
	Visuals.Empty();
	ShownTiles.Empty();
	XRay.Empty();
}

void AArenaActor::Rebuild(const FBattle& Battle)
{
	Clear();

	for (const FArenaCell& Cell : Battle.Arena.Cells)
	{
		constexpr double Gap = 5.0;
		const FQuat Rotation = CellRotation(Cell);
		const FVector Center = Cell.Position - Cell.Normal * (Cell.Thickness / 2.0);
		const FVector Scale((Cell.Width - Gap) / PrimitiveSize, (Cell.Length - Gap) / PrimitiveSize, Cell.Thickness / PrimitiveSize);
		Tiles.Add(AddPart(CubeMesh, RootComponent, FTransform(Rotation, Center, Scale), FLinearColor::Gray, true));
		Props.Add(AddPart(CubeMesh, RootComponent, FTransform(Rotation, Cell.Position), FLinearColor::White, false));
		ShownTiles.Add(EBattleTile::Ground);
		XRay.Add(false);
		ShowTile(Tiles.Num() - 1, Battle.Cells[Tiles.Num() - 1].Tile);
	}

	// The stars hang on the camera: it is the arena that turns, not the viewer.
	FRandomStream Random(Battle.Stage);
	for (int32 Star = 0; Star < 90; ++Star)
	{
		// Spread over the narrow view with a margin.
		const FVector Place(StarDistance, Random.FRandRange(-9000.f, 9000.f), Random.FRandRange(-9000.f, 9000.f));
		const FVector Scale(Random.FRandRange(0.3f, 1.f));
		AddScenery(SphereMesh, Camera, FTransform(FQuat::Identity, Place, Scale), FLinearColor(0.8f, 0.85f, 1.f), false);
	}

	for (int32 Unit = 0; Unit < Battle.Units.Num(); ++Unit)
	{
		AddUnit(Battle, Unit);
	}

	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		Player->SetViewTarget(this);
	}
	// Fit the arena with a margin.
	const double VisibleSize = Battle.Arena.Radius * 1.25 + 60.0;
	BuildPort(VisibleSize);
	Distance = VisibleSize / FMath::Tan(FMath::DegreesToRadians(FieldOfView * 9.0 / 16.0 / 2.0));
	CurrentEvent = Battle.Events.Num();
	bEventStarted = false;
	BuiltSerial = Garden->GetBattleSerial();
	SeenFocus = Battle.FocusSerial;
	Followed = Battle.FocusUnit;
	AimTarget = INDEX_NONE;
	bViewOutdated = false;
	if (Battle.Units.IsValidIndex(Followed))
	{
		const FArenaCell& Cell = Battle.Arena.Cells[Battle.Units[Followed].Cell];
		FloorNormal = Cell.Normal;
		// Looking along the tube keeps its open end in front of the camera.
		FloorUp = Battle.Arena.Shape == EArenaShape::Tube ? FVector::UpVector : Cell.Tangent;
		TurnTo(Battle, Battle.Units[Followed].Cell);
		View = TargetView;
	}
}

UStaticMesh* AArenaActor::FindMesh(EModelShape Shape) const
{
	switch (Shape)
	{
	case EModelShape::Cube: return CubeMesh;
	case EModelShape::Cone: return ConeMesh;
	case EModelShape::Cylinder: return CylinderMesh;
	default: return SphereMesh;
	}
}

void AArenaActor::AddScenery(UStaticMesh* Mesh, USceneComponent* Parent, const FTransform& Transform, const FLinearColor& Color, bool bGlow)
{
	// There are hundreds of parts but few colours, so materials are shared.
	const FLinearColor Key(Color.R, Color.G, Color.B, bGlow ? 1.f : 0.f);
	int32 Index = SceneryColors.Find(Key);
	const bool bNew = Index == INDEX_NONE;

	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
	Part->SetMobility(EComponentMobility::Movable);
	Part->SetStaticMesh(Mesh);
	Part->SetCastShadow(false);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetupAttachment(Parent);
	Part->SetRelativeTransform(Transform);
	if (bNew)
	{
		SetXRay(Part, bGlow);
		Paint(Part, Color, 1.f);
		Index = SceneryColors.Add(Key);
		SceneryMaterials.Add(Cast<UMaterialInstanceDynamic>(Part->GetMaterial(0)));
	}
	else
	{
		Part->SetMaterial(0, SceneryMaterials[Index]);
	}
	Part->RegisterComponent();
	Scenery.Add(Part);
}

void AArenaActor::BuildPort(double Size)
{
	PortPivot = AddPivot(RootComponent, FVector::ZeroVector);
	PortPivot->SetRelativeScale3D(FVector(Size / PrimitiveSize));
	for (int32 Group = 0; Group < static_cast<int32>(EPortGroup::Count); ++Group)
	{
		PortGroups.Add(AddPivot(PortPivot, FVector::ZeroVector));
	}
	for (const FPortPart& Item : PortModel::Build())
	{
		const FQuat PartRotation = FRotationMatrix::MakeFromZX(Item.Part.Up, Item.Part.Forward).ToQuat();
		const FTransform Place(PartRotation, Item.Part.Center, Item.Part.Size / PrimitiveSize);
		AddScenery(FindMesh(Item.Part.Shape), PortGroups[static_cast<int32>(Item.Group)], Place, Item.Part.Color, Item.bGlow);
	}
}

void AArenaActor::UpdatePort(float DeltaSeconds)
{
	// The viewer always looks at the port from the same side.
	const FQuat Eye = FRotator(-PortModel::ViewPitch, 0.0, 0.0).Quaternion();
	PortPivot->SetWorldRotation(View * Eye.Inverse());

	const double Time = GetWorld()->GetTimeSeconds();
	Excitement = FMath::Max(0.0, Excitement - DeltaSeconds * 0.7);
	const auto MoveGroup = [this](EPortGroup Group, const FVector& Location)
	{
		PortGroups[static_cast<int32>(Group)]->SetRelativeLocation(Location);
	};
	for (int32 Crowd = 0; Crowd < 3; ++Crowd)
	{
		const double Calm = 0.6 * FMath::Abs(FMath::Sin(Time * 1.5 + Crowd * 1.1));
		const double Jump = 9.0 * Excitement * FMath::Abs(FMath::Sin(Time * 9.0 + Crowd * 1.1));
		MoveGroup(static_cast<EPortGroup>(static_cast<int32>(EPortGroup::CrowdA) + Crowd), FVector(0.0, 0.0, Calm + Jump));
	}
	// Ships cross the sky and come back after a pause behind the edge of the screen.
	MoveGroup(EPortGroup::ShipNear, FVector(0.0, FMath::Fmod(Time * 22.0 + 300.0, 800.0) - 400.0, 3.0 * FMath::Sin(Time)));
	MoveGroup(EPortGroup::ShipFar, FVector(0.0, 450.0 - FMath::Fmod(Time * 13.0 + 350.0, 900.0), 2.0 * FMath::Sin(Time * 0.7)));
}

USceneComponent* AArenaActor::AddPivot(USceneComponent* Parent, const FVector& Location)
{
	USceneComponent* Pivot = NewObject<USceneComponent>(this);
	Pivot->SetMobility(EComponentMobility::Movable);
	Pivot->SetupAttachment(Parent);
	Pivot->SetRelativeLocation(Location);
	Pivot->RegisterComponent();
	return Pivot;
}

void AArenaActor::AddUnit(const FBattle& Battle, int32 Unit)
{
	const FBattleUnit& Source = Battle.Units[Unit];
	const FArenaCell& Cell = Battle.Arena.Cells[Source.Cell];

	FArenaUnitVisual Visual;
	Visual.Cell = Source.Cell;
	Visual.Health = Source.Health;
	Visual.Position = Cell.Position;
	Visual.Rotation = CellRotation(Cell);

	Visual.Look = Cell.Tangent;
	Visual.Pivot = AddPivot(RootComponent, FVector::ZeroVector);
	const FVector Neck(0.0, 0.0, NeckHeight);
	Visual.HeadPivot = AddPivot(Visual.Pivot, Neck);

	// The disc tells the side, the rim under it tells the rarity.
	const FLinearColor Team = Source.bPlayer ? FLinearColor(0.05f, 1.f, 0.15f) : FLinearColor(1.f, 0.04f, 0.04f);
	Visual.Parts.Add(AddPart(CylinderMesh, Visual.Pivot, FTransform(FQuat::Identity, FVector(0.0, 0.0, 3.0), FVector(0.88, 0.88, 0.04)), PrototypeUi::RarityTextColor(Source.Rarity), false));
	Visual.Parts.Add(AddPart(CylinderMesh, Visual.Pivot, FTransform(FQuat::Identity, FVector(0.0, 0.0, 4.0), FVector(0.76, 0.76, 0.06)), Team, false));

	const FVector Lift(0.0, 0.0, 5.0);
	for (const FModelPart& Part : PlantModels::Build(Source.Species, Source.Boss))
	{
		const FQuat PartRotation = FRotationMatrix::MakeFromZX(Part.Up, Part.Forward).ToQuat();
		const FVector Place = Part.Center + Lift - (Part.bHead ? Neck : FVector::ZeroVector);
		Visual.Parts.Add(AddPart(FindMesh(Part.Shape), Part.bHead ? Visual.HeadPivot : Visual.Pivot, FTransform(PartRotation, Place, Part.Size / PrimitiveSize), Part.Color, false));
	}

	Visual.Body = AddPart(CylinderMesh, Visual.Pivot, FTransform(FQuat::Identity, FVector(0.0, 0.0, 50.0), FVector(0.7, 0.7, 1.0)), FLinearColor::White, true);
	Visual.Body->SetVisibility(false);
	Visuals.Add(Visual);
}

void AArenaActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const FBattle* Battle = GetBattle();
	const bool bInBattle = Battle != nullptr;
	if (bArenaShown != bInBattle)
	{
		SetShown(bInBattle);
	}
	if (!Battle)
	{
		return;
	}
	if (BuiltSerial != Garden->GetBattleSerial())
	{
		Rebuild(*Battle);
	}
	PlayEvents(*Battle, DeltaSeconds);
	UpdateCamera(*Battle, DeltaSeconds);
	UpdatePort(DeltaSeconds);
	UpdateTiles(*Battle);
	UpdateUnits(*Battle, DeltaSeconds);
	UpdateEffects(DeltaSeconds);
}

void AArenaActor::ShowTile(int32 Cell, EBattleTile Tile)
{
	ShownTiles[Cell] = Tile;
	UStaticMeshComponent* Prop = Props[Cell];
	const bool bShow = !PropScale(Tile).IsZero();
	Prop->SetVisibility(bShow);
	if (bShow)
	{
		Prop->SetStaticMesh(Tile == EBattleTile::Rock ? CubeMesh
			: Tile == EBattleTile::Thorns ? ConeMesh
			: Tile == EBattleTile::Portal || Tile == EBattleTile::Spores ? CylinderMesh
			: SphereMesh);
		Paint(Prop, PropColor(Tile), 0.4f);
	}
}

void AArenaActor::UpdateTiles(const FBattle& Battle)
{
	const bool bInput = !IsBusy() && Battle.Phase == EBattlePhase::Player && Battle.Units.IsValidIndex(Battle.Selected);
	const FBattleUnit* Selected = bInput ? &Battle.Units[Battle.Selected] : nullptr;
	const TArray<int32> Cost = Selected ? Battle.Reach(Battle.Selected) : TArray<int32>();
	const double Time = GetWorld()->GetTimeSeconds();
	Previews.Init(0, Tiles.Num());
	Highlighted.Init(false, Tiles.Num());

	for (int32 Cell = 0; Cell < Tiles.Num(); ++Cell)
	{
		const EBattleTile Tile = ShownTiles[Cell];
		FLinearColor Color = TileColor(Tile);
		if (Battle.Cells[Cell].bMarked)
		{
			const float Pulse = 0.6f + 0.4f * static_cast<float>(FMath::Sin(Time * 6.0));
			Color = FLinearColor(1.f, 0.25f, 0.f) * Pulse;
		}
		if (Selected)
		{
			if (Battle.IsValidTarget(Battle.Selected, Selected->Cell, Battle.SelectedAbility, Cell))
			{
				Color = FLinearColor(1.f, 0.03f, 0.03f);
				Highlighted[Cell] = true;
				const int32 Target = Battle.UnitAt(Cell);
				if (Target != INDEX_NONE && !Battle.Units[Target].bPlayer)
				{
					Previews[Cell] = Battle.PreviewDamage(Battle.Selected, Selected->Cell, Battle.SelectedAbility, Target);
				}
			}
			else if (Cell == Selected->Cell)
			{
				Color = FLinearColor(1.f, 0.95f, 0.2f);
			}
			else if (Battle.SelectedAbility == INDEX_NONE && Cost[Cell] > 0)
			{
				// Keep some of the landscape colour visible under the highlight.
				Highlighted[Cell] = true;
				Color = Color * 0.35f + FLinearColor(0.05f, 0.45f, 1.f) * 0.65f;
			}
		}

		const FArenaCell& Place = Battle.Arena.Cells[Cell];
		UStaticMeshComponent* Prop = Props[Cell];
		const bool bXRay = IsBetweenCameraAndArena(Place);
		if (XRay[Cell] != bXRay)
		{
			XRay[Cell] = bXRay;
			SetXRay(Tiles[Cell], bXRay);
			SetXRay(Prop, bXRay);
			Paint(Prop, PropColor(Tile), 0.4f);
		}
		Paint(Tiles[Cell], Color, Highlighted[Cell] || Battle.Cells[Cell].bMarked ? 0.4f : 0.15f);

		if (Prop->IsVisible())
		{
			const FVector Scale = PropScale(Tile);
			const bool bFloats = Tile == EBattleTile::Seed || Tile == EBattleTile::Wormhole;
			const double Lift = Scale.Z * PrimitiveSize / 2.0 + (bFloats ? 14.0 + 6.0 * FMath::Sin(Time * 3.0 + Cell) : 0.0);
			Prop->SetWorldTransform(FTransform(CellRotation(Place), Place.Position + Place.Normal * Lift, Scale));
		}
	}
}

bool AArenaActor::IsBusy() const
{
	const FBattle* Battle = GetBattle();
	return Battle && BuiltSerial == Garden->GetBattleSerial() && CurrentEvent < Battle->Events.Num();
}

void AArenaActor::PlayEvents(const FBattle& Battle, float DeltaSeconds)
{
	while (Visuals.Num() < Battle.Units.Num())
	{
		AddUnit(Battle, Visuals.Num());
	}
	double TimeLeft = DeltaSeconds;
	while (CurrentEvent < Battle.Events.Num())
	{
		const FBattleEvent& Event = Battle.Events[CurrentEvent];
		if (!bEventStarted)
		{
			bEventStarted = true;
			EventTime = 0.0;
			EventDuration = BeginEvent(Battle, Event);
		}
		EventTime += TimeLeft;
		if (EventTime < EventDuration)
		{
			return;
		}
		TimeLeft = EventTime - EventDuration;
		FinishEvent(Event);
		bEventStarted = false;
		++CurrentEvent;
	}
}

double AArenaActor::BeginEvent(const FBattle& Battle, const FBattleEvent& Event)
{
	const auto AddFloat = [&](const FLinearColor& Color)
	{
		if (Event.Text.IsEmpty())
		{
			return;
		}
		FArenaFloat Float;
		Float.Point = GetCellPoint(Event.Cell, 80.0);
		Float.Text = Event.Text;
		Float.Color = Color;
		// Several numbers at one place go up as a ladder.
		for (const FArenaFloat& Other : Floats)
		{
			if (Other.Time < 0.3 && FVector::Dist(Other.Point, Float.Point) < 25.0)
			{
				Float.Point += Battle.Arena.Cells[Event.Cell].Normal * 30.0;
			}
		}
		Floats.Add(Float);
	};

	switch (Event.Kind)
	{
	case EBattleEvent::Walk:
		return 0.15;
	case EBattleEvent::Warp:
		AddBurst(Battle, Visuals[Event.Unit].Cell, 1.0, FLinearColor(0.1f, 0.5f, 1.f), 6);
		return 0.3;
	case EBattleEvent::Act:
	{
		const FLinearColor Color = AbilityColor(Event.Amount);
		const int32 Radius = Event.Amount == INDEX_NONE ? 0 : FMath::Min(PlantCatalog::Ability(Event.Amount).Radius, 3);
		const FVector Muzzle = GetUnitPoint(Event.Unit, HeadHeight);
		const FVector Target = GetCellPoint(Event.Cell, 45.0);
		if (Event.Cell == Visuals[Event.Unit].Cell || Battle.Arena.Distance(Event.Cell, Visuals[Event.Unit].Cell) <= 1)
		{
			AddEffect(Target, Target, 0.2, 1.0 + 2.0 * Radius, 0.35, Color);
			return 0.25;
		}
		AddEffect(Muzzle, Target, 0.25, 0.3, 0.28, Color);
		return 0.28;
	}
	case EBattleEvent::Health:
	{
		FArenaUnitVisual& Visual = Visuals[Event.Unit];
		const bool bHealed = Event.Amount > Visual.Health;
		AddFloat(bHealed ? FLinearColor(0.3f, 1.f, 0.4f) : FLinearColor(1.f, 0.8f, 0.1f));
		Visual.Health = Event.Amount;
		Visual.Punch = 1.0;
		if (Event.Amount <= 0)
		{
			AddBurst(Battle, Event.Cell, 0.8, FLinearColor(0.9f, 0.15f, 0.1f), 10);
			Excitement = 1.0;
			return 0.3;
		}
		return 0.12;
	}
	case EBattleEvent::Blast:
		Excitement = 1.0;
		AddFloat(FLinearColor(1.f, 0.5f, 0.05f));
		AddBurst(Battle, Event.Cell, Event.Text.IsEmpty() ? 1.2 : 2.8, FLinearColor(1.f, 0.35f, 0.02f), Event.Text.IsEmpty() ? 3 : 12);
		return Event.Text.IsEmpty() ? 0.04 : 0.25;
	case EBattleEvent::Tile:
		ShowTile(Event.Cell, static_cast<EBattleTile>(Event.Amount));
		return 0.0;
	default:
		AddFloat(FLinearColor(0.6f, 0.9f, 1.f));
		return 0.0;
	}
}

void AArenaActor::FinishEvent(const FBattleEvent& Event)
{
	if (Event.Kind == EBattleEvent::Walk || Event.Kind == EBattleEvent::Warp)
	{
		Visuals[Event.Unit].Cell = Event.Cell;
	}
	else if (Event.Kind == EBattleEvent::Act)
	{
		// Impact of a projectile. Area abilities cover their area.
		const FBattle* Battle = GetBattle();
		const int32 Radius = Event.Amount == INDEX_NONE ? 0 : FMath::Min(PlantCatalog::Ability(Event.Amount).Radius, 3);
		AddBurst(*Battle, Event.Cell, 0.8 + 2.0 * Radius, AbilityColor(Event.Amount), 5 + 3 * Radius);
	}
}

void AArenaActor::AddEffect(const FVector& Start, const FVector& End, double StartSize, double EndSize, double Duration, const FLinearColor& Color)
{
	FArenaEffect Effect;
	Effect.Part = AddPart(SphereMesh, RootComponent, FTransform(FQuat::Identity, Start, FVector(StartSize)), Color, false);
	SetXRay(Effect.Part, true);
	Paint(Effect.Part, Color, 0.8f);
	Effect.Start = Start;
	Effect.End = End;
	Effect.StartSize = StartSize;
	Effect.EndSize = EndSize;
	Effect.Duration = Duration;
	Effect.Color = Color;
	Effects.Add(Effect);
}

void AArenaActor::AddBurst(const FBattle& Battle, int32 Cell, double Size, const FLinearColor& Color, int32 Sparks)
{
	const FVector Normal = Battle.Arena.Cells[Cell].Normal;
	const FVector Point = GetCellPoint(Cell, 35.0);
	AddEffect(Point, Point, 0.2, Size, 0.35, Color);
	for (int32 Spark = 0; Spark < Sparks; ++Spark)
	{
		const FVector Direction = (FMath::VRand() + Normal * 0.8).GetSafeNormal();
		AddEffect(Point, Point + Direction * (Size * 45.0 + 50.0), 0.14, 0.02, FMath::FRandRange(0.3, 0.55), Color);
	}
}

void AArenaActor::UpdateEffects(float DeltaSeconds)
{
	for (int32 Index = Effects.Num() - 1; Index >= 0; --Index)
	{
		FArenaEffect& Effect = Effects[Index];
		Effect.Time += DeltaSeconds;
		const double Progress = Effect.Time / Effect.Duration;
		if (Progress >= 1.0)
		{
			Effect.Part->DestroyComponent();
			Effects.RemoveAt(Index);
			continue;
		}
		Effect.Part->SetWorldLocation(FMath::Lerp(Effect.Start, Effect.End, Progress));
		Effect.Part->SetWorldScale3D(FVector(FMath::Lerp(Effect.StartSize, Effect.EndSize, Progress)));
		Paint(Effect.Part, Effect.Color, static_cast<float>(0.8 * (1.0 - Progress * Progress)));
	}
	for (int32 Index = Floats.Num() - 1; Index >= 0; --Index)
	{
		Floats[Index].Time += DeltaSeconds;
		if (Floats[Index].Time >= FArenaFloat::Duration)
		{
			Floats.RemoveAt(Index);
		}
	}
}

FVector AArenaActor::FindOpponentDirection(const FBattle& Battle, int32 Unit) const
{
	const FVector Place = Visuals[Unit].Position;
	// An enemy chosen in the list is stared at, otherwise the nearest one.
	if (Unit == Followed && Visuals.IsValidIndex(AimTarget))
	{
		return Visuals[AimTarget].Position - Place;
	}
	FVector Best = Visuals[Unit].Look;
	double BestDistance = TNumericLimits<double>::Max();
	for (int32 Other = 0; Other < Visuals.Num(); ++Other)
	{
		const FVector Way = Visuals[Other].Position - Place;
		if (Visuals[Other].Health > 0 && Battle.Units[Other].bPlayer != Battle.Units[Unit].bPlayer && Way.Size() < BestDistance)
		{
			Best = Way;
			BestDistance = Way.Size();
		}
	}
	return Best;
}

void AArenaActor::UpdateUnits(const FBattle& Battle, float DeltaSeconds)
{
	const FBattleEvent* Event = bEventStarted && Battle.Events.IsValidIndex(CurrentEvent) ? &Battle.Events[CurrentEvent] : nullptr;
	const double Progress = Event && EventDuration > 0.0 ? FMath::Clamp(EventTime / EventDuration, 0.0, 1.0) : 0.0;

	for (int32 Index = 0; Index < Visuals.Num(); ++Index)
	{
		const FBattleUnit& Unit = Battle.Units[Index];
		FArenaUnitVisual& Visual = Visuals[Index];
		const FArenaCell& Cell = Battle.Arena.Cells[Visual.Cell];
		FVector Position = Cell.Position;
		FVector Up = Cell.Normal;
		double Stretch = 1.0;
		double Lean = 0.0;
		bool bTurnAtOnce = false;

		if (Event && Event->Unit == Index)
		{
			const FArenaCell& Goal = Battle.Arena.Cells[Event->Cell];
			if (Event->Kind == EBattleEvent::Walk)
			{
				Up = FMath::Lerp(Cell.Normal, Goal.Normal, Progress).GetSafeNormal();
				Visual.Look = Goal.Position - Cell.Position;
				Position = FMath::Lerp(Cell.Position, Goal.Position, Progress) + Up * (FMath::Sin(Progress * UE_DOUBLE_PI) * 22.0);
			}
			else if (Event->Kind == EBattleEvent::Warp)
			{
				// Shrink at the entrance, grow at the exit.
				if (Progress >= 0.5)
				{
					Position = Goal.Position;
					Up = Goal.Normal;
					bTurnAtOnce = true;
				}
				Stretch = FMath::Abs(1.0 - 2.0 * Progress);
			}
			else if (Event->Kind == EBattleEvent::Act)
			{
				const FVector Way = Goal.Position - Cell.Position;
				if (Event->Cell != Visual.Cell)
				{
					Visual.Look = Way;
				}
				Lean = 0.45 * FMath::Sin(Progress * UE_DOUBLE_PI);
				Position += Way.GetSafeNormal() * (FMath::Min(Way.Size() * 0.55, 60.0) * FMath::Sin(Progress * UE_DOUBLE_PI));
			}
		}
		if (!IsBusy())
		{
			Visual.Look = FindOpponentDirection(Battle, Index);
		}
		// Turn on the floor under the plant. Something right overhead gives no direction: keep the old one.
		FVector Facing = Visual.Look - Up * FVector::DotProduct(Visual.Look, Up);
		if (Facing.Size() < 10.0)
		{
			Facing = Visual.Rotation.GetForwardVector();
		}
		const FQuat Turned = FRotationMatrix::MakeFromZX(Up, Facing).ToQuat();
		Visual.Rotation = bTurnAtOnce ? Turned : FQuat::Slerp(Visual.Rotation, Turned, FMath::Clamp(DeltaSeconds * FacingSpeed, 0.0, 1.0));
		Visual.Position = Position;

		const bool bShown = Visual.Health > 0;
		const double Size = (Unit.Boss != EBossKind::None ? 1.5 : 1.0) * (bShown ? 1.0 : 0.0);
		Visual.Scale = FMath::Lerp(Visual.Scale, Size, FMath::Clamp(DeltaSeconds * GrowSpeed, 0.0, 1.0));
		Visual.Punch = FMath::Max(0.0, Visual.Punch - DeltaSeconds * 3.0);

		// Hits squash the plant, idle plants sway a little.
		const double Squash = 0.3 * FMath::Sin(Visual.Punch * UE_DOUBLE_PI);
		const double Time = GetWorld()->GetTimeSeconds() + Index * 0.9;
		const bool bAsleep = Unit.Sleep > 0;
		const double Sway = bAsleep ? 0.35 : 0.07 * FMath::Sin(Time * 2.0);
		Lean += bAsleep ? 0.25 : 0.04 * FMath::Sin(Time * 1.3);
		const double Full = FMath::Max(0.001, Visual.Scale * Stretch);
		Visual.Pivot->SetWorldTransform(FTransform(Visual.Rotation, Position, FVector(Full * (1.0 + Squash), Full * (1.0 + Squash), Full * (1.0 - Squash))));
		Visual.HeadPivot->SetRelativeRotation(FQuat(FVector::ForwardVector, Sway) * FQuat(FVector::RightVector, Lean));

		const ECollisionEnabled::Type Collision = bShown ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision;
		if (Visual.Body->GetCollisionEnabled() != Collision)
		{
			Visual.Body->SetCollisionEnabled(Collision);
		}
	}
}

void AArenaActor::AimAt(int32 Unit, int32 Enemy)
{
	Followed = Unit;
	AimTarget = Enemy;
}

FVector AArenaActor::RollUp(const FVector& Normal) const
{
	// Where the current screen-up direction goes when the arena rolls the shortest way onto a new floor.
	return FQuat::FindBetweenNormals(FloorNormal, Normal).RotateVector(FloorUp);
}

void AArenaActor::SetTargetView(double CornerDegrees)
{
	const double Tilt = FMath::DegreesToRadians(50.0);
	const double Corner = FMath::DegreesToRadians(CornerDegrees);
	const FVector Right = FVector::CrossProduct(FloorNormal, FloorUp);
	const FVector Side = Right * FMath::Sin(Corner) - FloorUp * FMath::Cos(Corner);
	const FVector From = FloorNormal * FMath::Cos(Tilt) + Side * FMath::Sin(Tilt);
	TargetView = FRotationMatrix::MakeFromXZ(-From, FloorNormal).ToQuat();
}

void AArenaActor::TurnTo(const FBattle& Battle, int32 Cell)
{
	const FVector Normal = Battle.Arena.Cells[Cell].Normal;
	FVector Up = RollUp(Normal);
	const bool bTube = Battle.Arena.Shape == EArenaShape::Tube;
	if (bTube)
	{
		Up = FVector(0.0, 0.0, Up.Z < -0.01 ? -1.0 : 1.0);
	}
	else
	{
		// Keep the room square to the screen.
		const FVector Size = Up.GetAbs();
		Up = Size.X >= Size.Y && Size.X >= Size.Z ? FVector(FMath::Sign(Up.X), 0.0, 0.0)
			: Size.Y >= Size.Z ? FVector(0.0, FMath::Sign(Up.Y), 0.0)
			: FVector(0.0, 0.0, FMath::Sign(Up.Z));
	}
	FloorNormal = Normal;
	FloorUp = (Up - Normal * FVector::DotProduct(Up, Normal)).GetSafeNormal();

	// Three-quarter view from a corner. A tube is seen more along its axis.
	SetTargetView(bTube ? 25.0 : 45.0);
}

void AArenaActor::LineUp(const FBattle& Battle, int32 Cell, int32 EnemyCell)
{
	const FArenaCell& Stand = Battle.Arena.Cells[Cell];
	FVector Way = Battle.Arena.Cells[EnemyCell].Position - Stand.Position;
	Way = Way - Stand.Normal * FVector::DotProduct(Way, Stand.Normal);
	// An enemy right overhead has no direction along the floor: keep the current one.
	const FVector Up = Way.Size() > 20.0 ? Way.GetSafeNormal() : RollUp(Stand.Normal);
	FloorNormal = Stand.Normal;
	FloorUp = Up;
	SetTargetView(0.0);
}

void AArenaActor::UpdateCamera(const FBattle& Battle, float DeltaSeconds)
{
	if (SeenFocus != Battle.FocusSerial)
	{
		SeenFocus = Battle.FocusSerial;
		Followed = Battle.FocusUnit;
		bViewOutdated |= AimTarget != INDEX_NONE;
		AimTarget = INDEX_NONE;
	}
	if (Visuals.IsValidIndex(AimTarget) && Visuals[AimTarget].Health <= 0)
	{
		AimTarget = INDEX_NONE;
		bViewOutdated = true;
	}
	if (Visuals.IsValidIndex(Followed))
	{
		const int32 Cell = Visuals[Followed].Cell;
		if (Visuals.IsValidIndex(AimTarget))
		{
			LineUp(Battle, Cell, Visuals[AimTarget].Cell);
		}
		else if (bViewOutdated || FVector::DotProduct(Battle.Arena.Cells[Cell].Normal, FloorNormal) < 0.999)
		{
			TurnTo(Battle, Cell);
			bViewOutdated = false;
		}
	}
	View = FQuat::Slerp(View, TargetView, FMath::Clamp(DeltaSeconds * TurnSpeed, 0.0, 1.0));
	const double ViewWidth = 2.0 * Distance * FMath::Tan(FMath::DegreesToRadians(FieldOfView / 2.0));
	const FVector Shift = View.GetRightVector() * (ViewOffset.X * ViewWidth) - View.GetUpVector() * (ViewOffset.Y * ViewWidth);
	Camera->SetWorldLocationAndRotation(View.GetForwardVector() * -Distance + Shift, View);
}

void AArenaActor::Zoom(double Steps)
{
	Distance = FMath::Clamp(Distance * FMath::Pow(0.9, Steps), 3000.0, 25000.0);
}

int32 AArenaActor::PickCell(const FVector& Origin, const FVector& Direction) const
{
	const FBattle* Battle = GetBattle();
	if (!Battle)
	{
		return INDEX_NONE;
	}

	// Look through everything along the ray and choose by meaning, not by depth.
	int32 Solid = INDEX_NONE;
	int32 UsefulSolid = INDEX_NONE;
	int32 UsefulXRay = INDEX_NONE;
	FCollisionQueryParams Params;
	constexpr int32 MaxHits = 12;
	for (int32 Attempt = 0; Attempt < MaxHits; ++Attempt)
	{
		FHitResult Hit;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Origin, Origin + Direction * TraceLength, ECC_Visibility, Params) || !Hit.GetComponent())
		{
			break;
		}
		const UPrimitiveComponent* Part = Hit.GetComponent();
		Params.AddIgnoredComponent(Part);

		for (int32 Unit = 0; Unit < Visuals.Num() && Unit < Battle->Units.Num(); ++Unit)
		{
			if (Visuals[Unit].Body.Get() == Part)
			{
				return Visuals[Unit].Cell;
			}
		}
		for (int32 Cell = 0; Cell < Tiles.Num(); ++Cell)
		{
			if (Tiles[Cell].Get() != Part)
			{
				continue;
			}
			const bool bUseful = Highlighted.IsValidIndex(Cell) && Highlighted[Cell];
			if (XRay[Cell])
			{
				UsefulXRay = bUseful && UsefulXRay == INDEX_NONE ? Cell : UsefulXRay;
			}
			else
			{
				Solid = Solid == INDEX_NONE ? Cell : Solid;
				UsefulSolid = bUseful && UsefulSolid == INDEX_NONE ? Cell : UsefulSolid;
			}
		}
	}
	return UsefulSolid != INDEX_NONE ? UsefulSolid : UsefulXRay != INDEX_NONE ? UsefulXRay : Solid;
}

FVector AArenaActor::GetCellPoint(int32 Cell, double Lift) const
{
	const FBattle* Battle = GetBattle();
	if (!Battle || !Battle->Arena.Cells.IsValidIndex(Cell))
	{
		return FVector::ZeroVector;
	}
	return Battle->Arena.Cells[Cell].Position + Battle->Arena.Cells[Cell].Normal * Lift;
}

FVector AArenaActor::GetUnitPoint(int32 Unit, double Lift) const
{
	if (!Visuals.IsValidIndex(Unit))
	{
		return FVector::ZeroVector;
	}
	return Visuals[Unit].Position + Visuals[Unit].Rotation.GetUpVector() * (Lift * Visuals[Unit].Scale);
}
