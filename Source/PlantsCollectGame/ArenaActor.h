#pragma once

#include "CoreMinimal.h"
#include "Battle.h"
#include "GameFramework/Actor.h"
#include "ArenaActor.generated.h"

class UCameraComponent;
class UDirectionalLightComponent;
class UGardenSubsystem;
class UMaterialInterface;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;

/** Placeholder plant made of engine primitives. */
USTRUCT()
struct FArenaUnitVisual
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<USceneComponent> Pivot;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Base;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Stem;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Head;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Crown;

	FVector Position = FVector::ZeroVector;
	FQuat Rotation = FQuat::Identity;
	double Scale = 1.0;
	double Punch = 0.0;
	int32 LastHealth = 0;
	bool bLastActed = false;
};

/** Draws the running battle in 3D and owns the orbiting camera. Rules live in FBattle. */
UCLASS()
class AArenaActor : public AActor
{
	GENERATED_BODY()

public:
	AArenaActor();
	virtual void Tick(float DeltaSeconds) override;

	const FBattle* GetBattle() const;

	// Camera. Rotation deltas are in degrees.
	void Orbit(double Yaw, double Pitch);
	void Zoom(double Steps);
	void FocusCell(int32 Cell);

	/** Moves the arena away from the interface panel: screen shift to the left and up, as a share of the distance. */
	void SetViewOffset(const FVector2D& Offset) { ViewOffset = Offset; }

	/** Visible cell under a world ray, or INDEX_NONE. */
	int32 PickCell(const FVector& Origin, const FVector& Direction) const;

	bool FacesCamera(int32 Cell) const;
	FVector GetCellPoint(int32 Cell, double Lift) const;
	FVector GetUnitPoint(int32 Unit, double Lift) const;

	/** Position on the screen plane relative to the arena centre, right and up, for markers of hidden units. */
	FVector2D GetScreenDirection(const FVector& Point) const;

	/** Damage the selected action would deal to a cell, 0 if none. */
	int32 GetPreview(int32 Cell) const { return Previews.IsValidIndex(Cell) ? Previews[Cell] : 0; }

protected:
	virtual void BeginPlay() override;

private:
	void Rebuild(const FBattle& Battle);
	void Clear();
	void UpdateTiles(const FBattle& Battle);
	void UpdateUnits(const FBattle& Battle, float DeltaSeconds);
	void UpdateCamera(const FBattle& Battle, float DeltaSeconds);
	void AddUnit(const FBattle& Battle, int32 Unit);

	UStaticMeshComponent* AddPart(UStaticMesh* Mesh, USceneComponent* Parent, const FTransform& Transform, const FLinearColor& Color, bool bPickable);
	static void Paint(UStaticMeshComponent* Part, const FLinearColor& Color);
	static FQuat CellRotation(const FArenaCell& Cell);

	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<UDirectionalLightComponent> Light;

	UPROPERTY() TObjectPtr<UStaticMesh> CubeMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> SphereMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> ConeMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> CylinderMesh;
	UPROPERTY() TObjectPtr<UMaterialInterface> BaseMaterial;

	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Tiles;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Props;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Scenery;
	UPROPERTY() TArray<FArenaUnitVisual> Visuals;

	TWeakObjectPtr<UGardenSubsystem> Garden;
	TArray<EBattleTile> ShownTiles;
	TArray<int32> Previews;

	int32 BuiltSerial = 0;
	int32 SeenFocus = 0;
	FQuat View = FQuat::Identity;
	FQuat TargetView = FQuat::Identity;
	bool bTurning = false;
	double Distance = 1000.0;
	FVector2D ViewOffset = FVector2D::ZeroVector;
};
