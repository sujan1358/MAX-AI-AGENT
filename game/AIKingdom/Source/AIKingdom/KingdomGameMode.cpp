// Fill out your copyright notice in the Description page of Project Settings.

#include "KingdomGameMode.h"

#include "Engine/GameInstance.h"
#include "KingdomBridgeSubsystem.h"

AKingdomGameMode::AKingdomGameMode() = default;

void AKingdomGameMode::BeginPlay()
{
	Super::BeginPlay();
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (UKingdomBridgeSubsystem* Bridge = GI->GetSubsystem<UKingdomBridgeSubsystem>())
		{
			Bridge->FetchWorldState();
		}
	}
}

void AKingdomGameMode::AdvanceKingdomTick()
{
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (UKingdomBridgeSubsystem* Bridge = GI->GetSubsystem<UKingdomBridgeSubsystem>())
		{
			Bridge->AdvanceWorldTick();
		}
	}
}

void AKingdomGameMode::SeedStarterNpcs()
{
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (UKingdomBridgeSubsystem* Bridge = GI->GetSubsystem<UKingdomBridgeSubsystem>())
		{
			Bridge->SeedStarterNpcs();
		}
	}
}
