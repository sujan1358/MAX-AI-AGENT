// Fill out your copyright notice in the Description page of Project Settings.

#include "KingdomBridgeSubsystem.h"
#include "Async/Async.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

static FKingdomWorldInfo ParseWorldInfo(const FString& JsonBody)
{
	FKingdomWorldInfo Info;
	TSharedPtr<FJsonObject> Obj;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonBody);
	if (FJsonSerializer::Deserialize(Reader, Obj) && Obj.IsValid())
	{
		Obj->TryGetStringField(TEXT("kingdom_name"), Info.KingdomName);
		Obj->TryGetNumberField(TEXT("day"), Info.Day);
		Obj->TryGetStringField(TEXT("time_of_day"), Info.TimeOfDay);
		Obj->TryGetNumberField(TEXT("prosperity"), Info.Prosperity);
		Obj->TryGetNumberField(TEXT("treasury"), Info.Treasury);
		Obj->TryGetStringField(TEXT("alert_level"), Info.AlertLevel);
	}
	return Info;
}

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

void UKingdomBridgeSubsystem::FetchWorldState()
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.FetchWorldState([WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnWorldStateReceived.Broadcast(bSuccess, Body);
				Self->OnWorldInfoUpdated.Broadcast(bSuccess, ParseWorldInfo(Body));
			}
		});
	});
}

void UKingdomBridgeSubsystem::AdvanceWorldTick()
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.AdvanceWorldTick([WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnWorldStateReceived.Broadcast(bSuccess, Body);
				Self->OnWorldInfoUpdated.Broadcast(bSuccess, ParseWorldInfo(Body));
			}
		});
	});
}

void UKingdomBridgeSubsystem::FetchNpcs()
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.FetchNpcs([WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnNpcsReceived.Broadcast(bSuccess, Body);
			}
		});
	});
}

void UKingdomBridgeSubsystem::SeedStarterNpcs()
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.SeedStarterNpcs([WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnNpcsReceived.Broadcast(bSuccess, Body);
			}
		});
	});
}

void UKingdomBridgeSubsystem::InteractWithNpc(int32 NpcId, const FString& Message)
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.InteractWithNpc(NpcId, Message, [WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnNpcInteracted.Broadcast(bSuccess, Body);
			}
		});
	});
}

void UKingdomBridgeSubsystem::UpsertNpc(
	const FString& Name,
	const FString& Role,
	const FString& Mood,
	const FString& Location)
{
	TWeakObjectPtr<UKingdomBridgeSubsystem> WeakThis(this);
	CoreBridge.UpsertNpc(Name, Role, Mood, Location, [WeakThis](bool bSuccess, const FString& Body)
	{
		AsyncTask(ENamedThreads::GameThread, [WeakThis, bSuccess, Body]()
		{
			if (UKingdomBridgeSubsystem* Self = WeakThis.Get())
			{
				Self->OnNpcUpserted.Broadcast(bSuccess, Body);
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
