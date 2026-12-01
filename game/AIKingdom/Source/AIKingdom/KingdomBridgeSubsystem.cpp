// Fill out your copyright notice in the Description page of Project Settings.

#include "KingdomBridgeSubsystem.h"
#include "Async/Async.h"

void UKingdomBridgeSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
}

void UKingdomBridgeSubsystem::ConfigureEndpoints(const FString& InBackendUrl, const FString& InMaxApiUrl)
{
	CoreBridge.SetBackendUrl(InBackendUrl);
	CoreBridge.SetMaxApiUrl(InMaxApiUrl);
}

void UKingdomBridgeSubsystem::CheckBackendHealth()
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.CheckBackendHealth([WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnHealthChecked.Broadcast(bSuccess, Body);
			}
		});
	});
}

void UKingdomBridgeSubsystem::CreateKingdomTask(const FString& Title, const FString& Description)
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.CreateKingdomTask(Title, Description, [WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnTaskCreated.Broadcast(bSuccess, Body);
			}
		});
	});
}

void UKingdomBridgeSubsystem::AskMaxAgent(const FString& Prompt)
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.AskMaxAgent(Prompt, [WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnMaxResponded.Broadcast(bSuccess, Body);
			}
		});
	});
}

void UKingdomBridgeSubsystem::FetchMaxStatus()
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.FetchMaxStatus([WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnMaxStatusReceived.Broadcast(bSuccess, Body);
			}
		});
	});
}
