// Fill out your copyright notice in the Description page of Project Settings.

#include "KingdomNPC.h"

#include "Engine/GameInstance.h"
#include "KingdomBridgeSubsystem.h"

AKingdomNPC::AKingdomNPC()
{
	PrimaryActorTick.bCanEverTick = false;
}

void AKingdomNPC::BeginPlay()
{
	Super::BeginPlay();
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (UKingdomBridgeSubsystem* Bridge = GI->GetSubsystem<UKingdomBridgeSubsystem>())
		{
			Bridge->OnNpcInteracted.AddDynamic(this, &AKingdomNPC::HandleNpcInteracted);
		}
	}
}

void AKingdomNPC::SyncNpcToBackend()
{
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (UKingdomBridgeSubsystem* Bridge = GI->GetSubsystem<UKingdomBridgeSubsystem>())
		{
			Bridge->UpsertNpc(NpcName, NpcRole, Mood, LocationName);
		}
	}
}

void AKingdomNPC::Interact(const FString& PlayerMessage)
{
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (UKingdomBridgeSubsystem* Bridge = GI->GetSubsystem<UKingdomBridgeSubsystem>())
		{
			Bridge->InteractWithNpc(NpcId, PlayerMessage);
		}
	}
}

void AKingdomNPC::HandleNpcInteracted(bool bSuccess, const FString& ResponseJson)
{
	OnNpcDialogueReceived.Broadcast(bSuccess, ResponseJson);
}
