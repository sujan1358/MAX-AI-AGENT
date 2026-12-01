// Fill out your copyright notice in the Description page of Project Settings.

#include "KingdomWorldManager.h"

#include "Engine/GameInstance.h"
#include "KingdomBridgeSubsystem.h"

AKingdomWorldManager::AKingdomWorldManager()
{
	PrimaryActorTick.bCanEverTick = false;
}

void AKingdomWorldManager::BeginPlay()
{
	Super::BeginPlay();

	if (UKingdomBridgeSubsystem* Bridge = GetBridge())
	{
		Bridge->ConfigureEndpoints(BackendUrl, MaxApiUrl);
		Bridge->OnHealthChecked.AddDynamic(this, &AKingdomWorldManager::HandleHealthChecked);
		Bridge->OnWorldStateReceived.AddDynamic(this, &AKingdomWorldManager::HandleWorldStateReceived);
		Bridge->OnNpcsReceived.AddDynamic(this, &AKingdomWorldManager::HandleNpcsReceived);
		Bridge->OnMaxResponded.AddDynamic(this, &AKingdomWorldManager::HandleMaxResponded);

		if (bSyncOnBeginPlay)
		{
			RefreshKingdomFromBackend();
		}
	}
}

UKingdomBridgeSubsystem* AKingdomWorldManager::GetBridge() const
{
	if (const UGameInstance* GI = GetGameInstance())
	{
		return GI->GetSubsystem<UKingdomBridgeSubsystem>();
	}
	return nullptr;
}

void AKingdomWorldManager::RefreshKingdomFromBackend()
{
	if (UKingdomBridgeSubsystem* Bridge = GetBridge())
	{
		Bridge->CheckBackendHealth();
		Bridge->FetchWorldState();
		Bridge->FetchNpcs();
	}
}

void AKingdomWorldManager::AskMaxFromWorld(const FString& Prompt)
{
	if (UKingdomBridgeSubsystem* Bridge = GetBridge())
	{
		Bridge->AskMaxAgent(Prompt);
	}
}

void AKingdomWorldManager::SubmitKingdomTask(const FString& Title, const FString& Description)
{
	if (UKingdomBridgeSubsystem* Bridge = GetBridge())
	{
		Bridge->CreateKingdomTask(Title, Description);
	}
}

void AKingdomWorldManager::HandleHealthChecked(bool bSuccess, const FString& ResponseJson)
{
	UE_LOG(LogTemp, Log, TEXT("[AIKingdom] Backend health (%s): %s"),
		bSuccess ? TEXT("OK") : TEXT("ERR"), *ResponseJson);
}

void AKingdomWorldManager::HandleWorldStateReceived(bool bSuccess, const FString& ResponseJson)
{
	UE_LOG(LogTemp, Log, TEXT("[AIKingdom] World state (%s): %s"),
		bSuccess ? TEXT("OK") : TEXT("ERR"), *ResponseJson);
}

void AKingdomWorldManager::HandleNpcsReceived(bool bSuccess, const FString& ResponseJson)
{
	UE_LOG(LogTemp, Log, TEXT("[AIKingdom] NPCs (%s): %s"),
		bSuccess ? TEXT("OK") : TEXT("ERR"), *ResponseJson);
}

void AKingdomWorldManager::HandleMaxResponded(bool bSuccess, const FString& ResponseJson)
{
	UE_LOG(LogTemp, Log, TEXT("[AIKingdom] MAX response (%s): %s"),
		bSuccess ? TEXT("OK") : TEXT("ERR"), *ResponseJson);
}
