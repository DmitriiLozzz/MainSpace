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
#include "PrototypeUi.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr double PrimitiveSize = 100.0;	// Engine primitives are 100 units across.
	constexpr double TurnSpeed = 4.0;
	constexpr double WalkSpeed = 9.0;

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

	FLinearColor ElementColor(EPlantElement Element)
	{
		switch (Element)
		{
		case EPlantElement::Water: return FLinearColor(0.05f, 0.4f, 1.f);
		case EPlantElement::Sun: return FLinearColor(1.f, 0.65f, 0.02f);
		case EPlantElement::Shade: return FLinearColor(0.45f, 0.1f, 0.9f);
		default: return FLinearColor(0.45f, 0.22f, 0.08f);
		}
	}
}

AArenaActor::AArenaActor()
{
	PrimaryActorTick.bCanEverTick = true;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(RootComponent);
	Camera->SetFieldOfView(50.f);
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
	for (const FArenaUnitVisual& Visual : Visuals)
	{
		Visual.Base->DestroyComponent();
		Visual.Stem->DestroyComponent();
		Visual.Head->DestroyComponent();
		Visual.Crown->DestroyComponent();
		Visual.Pivot->DestroyComponent();
	}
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
		Props.Last()->SetVisibility(false);
	}

	// The stars hang on the camera: it is the arena that turns, not the viewer.
	FRandomStream Random(Battle.Stage);
	for (int32 Star = 0; Star < 90; ++Star)
	{
		const FVector Place(7000.0, Random.FRandRange(-4500.f, 4500.f), Random.FRandRange(-4500.f, 4500.f));
		const FVector Scale(Random.FRandRange(0.1f, 0.4f));
		Scenery.Add(AddPart(SphereMesh, Camera, FTransform(FQuat::Identity, Place, Scale), FLinearColor(0.8f, 0.85f, 1.f), false));
	}

	for (int32 Unit = 0; Unit < Battle.Units.Num(); ++Unit)
	{
		AddUnit(Battle, Unit);
	}

	if (APlayerController* Player = GetWorld()->GetFirstPlayerController())
	{
		Player->SetViewTarget(this);
	}
	Distance = Battle.Arena.Radius * 4.6 + 150.0;
	BuiltSerial = Garden->GetBattleSerial();
	SeenFocus = Battle.FocusSerial;
	Followed = Battle.FocusUnit;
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

void AArenaActor::AddUnit(const FBattle& Battle, int32 Unit)
{
	const FBattleUnit& Source = Battle.Units[Unit];
	const FArenaCell& Cell = Battle.Arena.Cells[Source.Cell];

	FArenaUnitVisual Visual;
	Visual.Position = Cell.Position;
	Visual.Rotation = CellRotation(Cell);
	Visual.LastHealth = Source.Health;
	Visual.LastWarps = Source.Warps;

	USceneComponent* Pivot = NewObject<USceneComponent>(this);
	Pivot->SetMobility(EComponentMobility::Movable);
	Pivot->SetupAttachment(RootComponent);
	Pivot->RegisterComponent();
	Visual.Pivot = Pivot;

	// The silhouette tells the element, the base tells the side, the crown tells the rarity.
	UStaticMesh* HeadMesh = Source.Element == EPlantElement::Water ? SphereMesh
		: Source.Element == EPlantElement::Sun ? ConeMesh
		: Source.Element == EPlantElement::Shade ? CylinderMesh
		: CubeMesh;
	const FLinearColor Team = Source.bPlayer ? FLinearColor(0.05f, 1.f, 0.15f) : FLinearColor(1.f, 0.04f, 0.04f);
	Visual.Base = AddPart(CylinderMesh, Pivot, FTransform(FQuat::Identity, FVector(0.0, 0.0, 6.0), FVector(0.7, 0.7, 0.12)), Team, true);
	Visual.Stem = AddPart(CylinderMesh, Pivot, FTransform(FQuat::Identity, FVector(0.0, 0.0, 25.0), FVector(0.12, 0.12, 0.4)), FLinearColor(0.05f, 0.4f, 0.05f), true);
	Visual.Head = AddPart(HeadMesh, Pivot, FTransform(FQuat::Identity, FVector(0.0, 0.0, 62.0), FVector(0.42)), ElementColor(Source.Element), true);
	Visual.Crown = AddPart(SphereMesh, Pivot, FTransform(FQuat::Identity, FVector(0.0, 0.0, 92.0), FVector(0.16)), PrototypeUi::RarityTextColor(Source.Rarity), false);
	Visuals.Add(Visual);
}

void AArenaActor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const FBattle* Battle = GetBattle();
	if (!Battle)
	{
		return;
	}
	if (BuiltSerial != Garden->GetBattleSerial())
	{
		Rebuild(*Battle);
	}
	UpdateCamera(*Battle, DeltaSeconds);
	UpdateTiles(*Battle);
	UpdateUnits(*Battle, DeltaSeconds);
}

void AArenaActor::UpdateTiles(const FBattle& Battle)
{
	const bool bInput = Battle.Phase == EBattlePhase::Player && Battle.Units.IsValidIndex(Battle.Selected);
	const FBattleUnit* Selected = bInput ? &Battle.Units[Battle.Selected] : nullptr;
	const TArray<int32> Cost = Selected ? Battle.Reach(Battle.Selected) : TArray<int32>();
	const double Time = GetWorld()->GetTimeSeconds();
	Previews.Init(0, Tiles.Num());
	Highlighted.Init(false, Tiles.Num());

	for (int32 Cell = 0; Cell < Tiles.Num(); ++Cell)
	{
		const EBattleTile Tile = Battle.Cells[Cell].Tile;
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

		if (ShownTiles[Cell] != Tile)
		{
			ShownTiles[Cell] = Tile;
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
		if (Prop->IsVisible())
		{
			const FVector Scale = PropScale(Tile);
			const bool bFloats = Tile == EBattleTile::Seed || Tile == EBattleTile::Wormhole;
			const double Lift = Scale.Z * PrimitiveSize / 2.0 + (bFloats ? 14.0 + 6.0 * FMath::Sin(Time * 3.0 + Cell) : 0.0);
			Prop->SetWorldTransform(FTransform(CellRotation(Place), Place.Position + Place.Normal * Lift, Scale));
		}
	}
}

void AArenaActor::UpdateUnits(const FBattle& Battle, float DeltaSeconds)
{
	while (Visuals.Num() < Battle.Units.Num())
	{
		AddUnit(Battle, Visuals.Num());
	}
	for (int32 Index = 0; Index < Battle.Units.Num(); ++Index)
	{
		const FBattleUnit& Unit = Battle.Units[Index];
		const FArenaCell& Cell = Battle.Arena.Cells[Unit.Cell];
		FArenaUnitVisual& Visual = Visuals[Index];

		if (Visual.LastHealth != Unit.Health || (Unit.bActed && !Visual.bLastActed))
		{
			Visual.Punch = 1.0;
		}
		Visual.LastHealth = Unit.Health;
		Visual.bLastActed = Unit.bActed;
		Visual.Punch = FMath::Max(0.0, Visual.Punch - DeltaSeconds * 3.0);

		if (Visual.LastWarps != Unit.Warps)
		{
			// Vanish and grow back at the exit instead of sliding there.
			Visual.LastWarps = Unit.Warps;
			Visual.Position = Cell.Position;
			Visual.Rotation = CellRotation(Cell);
			Visual.Scale = 0.0;
		}
		const double Blend = FMath::Clamp(DeltaSeconds * WalkSpeed, 0.0, 1.0);
		const double Way = FVector::Dist(Visual.Position, Cell.Position);
		Visual.Position = FMath::Lerp(Visual.Position, Cell.Position, Blend);
		Visual.Rotation = FQuat::Slerp(Visual.Rotation, CellRotation(Cell), Blend);
		const double Size = (Unit.Boss != EBossKind::None ? 1.5 : 1.0) * (Unit.IsAlive() ? 1.0 : 0.0);
		Visual.Scale = FMath::Lerp(Visual.Scale, Size, Blend);

		// Hop over the edges while walking.
		const FVector Hop = Cell.Normal * FMath::Min(Way * 0.35, 60.0);
		const double Shown = FMath::Max(0.001, Visual.Scale * (1.0 + 0.35 * FMath::Sin(Visual.Punch * UE_DOUBLE_PI)));
		Visual.Pivot->SetWorldTransform(FTransform(Visual.Rotation, Visual.Position + Hop, FVector(Shown)));

		const ECollisionEnabled::Type Collision = Unit.IsAlive() ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision;
		if (Visual.Head->GetCollisionEnabled() != Collision)
		{
			Visual.Base->SetCollisionEnabled(Collision);
			Visual.Stem->SetCollisionEnabled(Collision);
			Visual.Head->SetCollisionEnabled(Collision);
		}
	}
}

void AArenaActor::TurnTo(const FBattle& Battle, int32 Cell)
{
	// Roll the arena the shortest way until the plane of the cell becomes the floor.
	const FVector Normal = Battle.Arena.Cells[Cell].Normal;
	FVector Up = FQuat::FindBetweenNormals(FloorNormal, Normal).RotateVector(FloorUp);
	if (Battle.Arena.Shape == EArenaShape::Box)
	{
		// Keep the room square to the screen.
		const FVector Size = Up.GetAbs();
		Up = Size.X >= Size.Y && Size.X >= Size.Z ? FVector(FMath::Sign(Up.X), 0.0, 0.0)
			: Size.Y >= Size.Z ? FVector(0.0, FMath::Sign(Up.Y), 0.0)
			: FVector(0.0, 0.0, FMath::Sign(Up.Z));
	}
	FloorNormal = Normal;
	FloorUp = (Up - Normal * FVector::DotProduct(Up, Normal)).GetSafeNormal();

	const double Tilt = FMath::DegreesToRadians(32.0);
	const FVector From = FloorNormal * FMath::Cos(Tilt) - FloorUp * FMath::Sin(Tilt);
	TargetView = FRotationMatrix::MakeFromXZ(-From, FloorUp).ToQuat();
}

void AArenaActor::UpdateCamera(const FBattle& Battle, float DeltaSeconds)
{
	if (SeenFocus != Battle.FocusSerial)
	{
		SeenFocus = Battle.FocusSerial;
		Followed = Battle.FocusUnit;
	}
	if (Battle.Units.IsValidIndex(Followed))
	{
		const int32 Cell = Battle.Units[Followed].Cell;
		if (FVector::DotProduct(Battle.Arena.Cells[Cell].Normal, FloorNormal) < 0.999)
		{
			TurnTo(Battle, Cell);
		}
	}
	View = FQuat::Slerp(View, TargetView, FMath::Clamp(DeltaSeconds * TurnSpeed, 0.0, 1.0));
	const FVector Shift = View.GetRightVector() * (ViewOffset.X * Distance) - View.GetUpVector() * (ViewOffset.Y * Distance);
	Camera->SetWorldLocationAndRotation(View.GetForwardVector() * -Distance + Shift, View);
}

void AArenaActor::Zoom(double Steps)
{
	Distance = FMath::Clamp(Distance * FMath::Pow(0.9, Steps), 600.0, 4000.0);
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
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Origin, Origin + Direction * 20000.0, ECC_Visibility, Params) || !Hit.GetComponent())
		{
			break;
		}
		const UPrimitiveComponent* Part = Hit.GetComponent();
		Params.AddIgnoredComponent(Part);

		for (int32 Unit = 0; Unit < Visuals.Num() && Unit < Battle->Units.Num(); ++Unit)
		{
			if (Visuals[Unit].Base.Get() == Part || Visuals[Unit].Stem.Get() == Part || Visuals[Unit].Head.Get() == Part)
			{
				return Battle->Units[Unit].Cell;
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
