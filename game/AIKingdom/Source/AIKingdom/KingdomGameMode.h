// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "KingdomGameMode.generated.h"

/**
 * Default GameMode for AI Kingdom levels, providing Blueprint-callable
 * controls for world simulation ticks and starter NPC seeding.
 */
UCLASS(Blueprintable)
class AIKINGDOM_API AKingdomGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AKingdomGameMode();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|Simulation")
	void AdvanceKingdomTick();

	UFUNCTION(BlueprintCallable, Category = "AI Kingdom|Simulation")
	void SeedStarterNpcs();

protected:
	virtual void BeginPlay() override;
};
