// Fill out your copyright notice in the Description page of Project Settings.

#include "KingdomHUDWidget.h"

#include "Engine/GameInstance.h"

void UKingdomHUDWidget::NativeConstruct()
{
	Super::NativeConstruct();
	BindToKingdomBridge();
}

void UKingdomHUDWidget::BindToKingdomBridge()
{
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (UKingdomBridgeSubsystem* Bridge = GI->GetSubsystem<UKingdomBridgeSubsystem>())
		{
			Bridge->OnWorldInfoUpdated.RemoveDynamic(this, &UKingdomHUDWidget::HandleWorldInfoUpdated);
			Bridge->OnMaxResponded.RemoveDynamic(this, &UKingdomHUDWidget::HandleMaxResponded);
			Bridge->OnWorldInfoUpdated.AddDynamic(this, &UKingdomHUDWidget::HandleWorldInfoUpdated);
			Bridge->OnMaxResponded.AddDynamic(this, &UKingdomHUDWidget::HandleMaxResponded);
		}
	}
}

void UKingdomHUDWidget::RequestWorldRefresh()
{
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (UKingdomBridgeSubsystem* Bridge = GI->GetSubsystem<UKingdomBridgeSubsystem>())
		{
			Bridge->FetchWorldState();
		}
	}
}

void UKingdomHUDWidget::SendPromptToMax(const FString& Prompt)
{
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (UKingdomBridgeSubsystem* Bridge = GI->GetSubsystem<UKingdomBridgeSubsystem>())
		{
			Bridge->AskMaxAgent(Prompt);
		}
	}
}

void UKingdomHUDWidget::HandleWorldInfoUpdated(bool bSuccess, const FKingdomWorldInfo& WorldInfo)
{
	if (bSuccess)
	{
		LatestWorldInfo = WorldInfo;
	}
	OnWorldHudRefreshed(bSuccess, WorldInfo);
}

void UKingdomHUDWidget::HandleMaxResponded(bool bSuccess, const FString& ResponseJson)
{
	OnMaxHudReply(bSuccess, ResponseJson);
}
