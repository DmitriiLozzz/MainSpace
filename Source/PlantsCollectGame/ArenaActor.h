#pragma once

#include "CoreMinimal.h"
#include "Battle.h"
#include "GameFramework/Actor.h"
#include "PlantModels.h"
#include "ArenaActor.generated.h"

class UCameraComponent;
class UDirectionalLightComponent;
class UGardenSubsystem;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTexture;

/** Plant made of engine primitives, see PlantModels. */
USTRUCT()
struct FArenaUnitVisual
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<USceneComponent> Pivot;
	UPROPERTY() TObjectPtr<USceneComponent> HeadPivot;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Body;	// Invisible, catches taps.
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Parts;

	// Shown state: follows the played events, not the rules.
	int32 Cell = 0;
	int32 Health = 0;
	FVector Position = FVector::ZeroVector;
	FQuat Rotation = FQuat::Identity;
	FVector Look = FVector::ForwardVector;	// Where the plant wants to face.
	double Scale = 0.0;
	double Punch = 0.0;
};

/** A short-lived translucent ball: a projectile, a flash or a spark. */
USTRUCT()
struct FArenaEffect
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<UStaticMeshComponent> Part;

	FVector Start = FVector::ZeroVector;
	FVector End = FVector::ZeroVector;
	double StartSize = 0.2;
	double EndSize = 0.2;
	double Time = 0.0;
	double Duration = 0.3;
	FLinearColor Color = FLinearColor::White;
};

/** Text flying up from a cell. */
struct FArenaFloat
{
	FVector Point = FVector::ZeroVector;
	FString Text;
	FLinearColor Color = FLinearColor::White;
	double Time = 0.0;

	static constexpr double Duration = 1.1;
};

/**
 * Draws the running battle in 3D. The player does not control the camera: the arena turns so that the plane
 * under the current unit becomes the floor, the pirate port around it stays where it is on the screen. Walls in front of the camera turn into see-through X-ray.
 * Rules live in FBattle.
 */
UCLASS()
class AArenaActor : public AActor
{
	GENERATED_BODY()

public:
	AArenaActor();
	virtual void Tick(float DeltaSeconds) override;

	const FBattle* GetBattle() const;

	/** True while events of the battle are still being played. */
	bool IsBusy() const;

	void Zoom(double Steps);

	/**
	 * Turns the arena so that the camera, a unit and its enemy line up, the enemy behind the unit.
	 * Holds until the battle asks to show another unit.
	 */
	void AimAt(int32 Unit, int32 Enemy);
	int32 GetAimTarget() const { return AimTarget; }

	/** Moves the arena away from the interface panel: screen shift to the left and up, as a share of the screen width. */
	void SetViewOffset(const FVector2D& Offset) { ViewOffset = Offset; }

	/** The most sensible cell under a world ray, or INDEX_NONE: X-ray walls do not block what is behind them. */
	int32 PickCell(const FVector& Origin, const FVector& Direction) const;

	FVector GetCellPoint(int32 Cell, double Lift) const;
	FVector GetUnitPoint(int32 Unit, double Lift) const;
	int32 GetShownHealth(int32 Unit) const { return Visuals.IsValidIndex(Unit) ? Visuals[Unit].Health : 0; }
	const TArray<FArenaFloat>& GetFloats() const { return Floats; }

	/** Damage the selected action would deal to a cell, 0 if none. */
	int32 GetPreview(int32 Cell) const { return Previews.IsValidIndex(Cell) ? Previews[Cell] : 0; }

protected:
	virtual void BeginPlay() override;

private:
	/** The arena and its light exist on the screen only during a battle. */
	void SetShown(bool bNewShown);
	void Rebuild(const FBattle& Battle);
	void Clear();
	void ShowTile(int32 Cell, EBattleTile Tile);
	void UpdateTiles(const FBattle& Battle);
	void PlayEvents(const FBattle& Battle, float DeltaSeconds);
	double BeginEvent(const FBattle& Battle, const FBattleEvent& Event);
	void FinishEvent(const FBattleEvent& Event);
	void UpdateEffects(float DeltaSeconds);
	void AddEffect(const FVector& Start, const FVector& End, double StartSize, double EndSize, double Duration, const FLinearColor& Color);
	void AddBurst(const FBattle& Battle, int32 Cell, double Size, const FLinearColor& Color, int32 Sparks);
	void UpdateUnits(const FBattle& Battle, float DeltaSeconds);
	void UpdateCamera(const FBattle& Battle, float DeltaSeconds);
	void TurnTo(const FBattle& Battle, int32 Cell);
	void LineUp(const FBattle& Battle, int32 Cell, int32 EnemyCell);
	FVector RollUp(const FVector& Normal) const;
	void SetTargetView(double CornerDegrees);
	void SetXRay(UStaticMeshComponent* Part, bool bXRay);
	bool IsBetweenCameraAndArena(const FArenaCell& Cell) const;
	FVector FindOpponentDirection(const FBattle& Battle, int32 Unit) const;
	USceneComponent* AddPivot(USceneComponent* Parent, const FVector& Location);
	void BuildPort(double Size);
	void UpdatePort(float DeltaSeconds);
	void AddScenery(UStaticMesh* Mesh, USceneComponent* Parent, const FTransform& Transform, const FLinearColor& Color, bool bGlow);
	UStaticMesh* FindMesh(EModelShape Shape) const;
	void AddUnit(const FBattle& Battle, int32 Unit);

	UStaticMeshComponent* AddPart(UStaticMesh* Mesh, USceneComponent* Parent, const FTransform& Transform, const FLinearColor& Color, bool bPickable);
	static void Paint(UStaticMeshComponent* Part, const FLinearColor& Color, float XRayOpacity = 0.2f);
	static FQuat CellRotation(const FArenaCell& Cell);

	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<UDirectionalLightComponent> Light;

	UPROPERTY() TObjectPtr<UStaticMesh> CubeMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> SphereMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> ConeMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> CylinderMesh;
	UPROPERTY() TObjectPtr<UMaterialInterface> BaseMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> XRayMaterial;
	UPROPERTY() TObjectPtr<UTexture> WhiteTexture;

	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Tiles;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Props;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Scenery;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> SceneryMaterials;	// One for every colour.
	UPROPERTY() TObjectPtr<USceneComponent> PortPivot;
	UPROPERTY() TArray<TObjectPtr<USceneComponent>> PortGroups;
	UPROPERTY() TArray<FArenaUnitVisual> Visuals;
	UPROPERTY() TArray<FArenaEffect> Effects;

	TWeakObjectPtr<UGardenSubsystem> Garden;
	TArray<EBattleTile> ShownTiles;
	TArray<int32> Previews;
	TArray<bool> Highlighted;	// Cells the player can act on now.
	TArray<bool> XRay;

	TArray<FLinearColor> SceneryColors;	// Alpha is 1 for neon, matches SceneryMaterials.
	double Excitement = 0.0;	// The crowd jumps after blasts and deaths.

	TArray<FArenaFloat> Floats;
	int32 CurrentEvent = 0;
	bool bEventStarted = false;
	double EventTime = 0.0;
	double EventDuration = 0.0;

	bool bArenaShown = true;
	int32 BuiltSerial = 0;
	int32 SeenFocus = 0;
	int32 Followed = INDEX_NONE;
	int32 AimTarget = INDEX_NONE;
	bool bViewOutdated = false;
	FVector FloorNormal = FVector::UpVector;
	FVector FloorUp = FVector::ForwardVector;	// Direction on the floor that points up on the screen.
	FQuat View = FQuat::Identity;
	FQuat TargetView = FQuat::Identity;
	double Distance = 1000.0;
	FVector2D ViewOffset = FVector2D::ZeroVector;
};
