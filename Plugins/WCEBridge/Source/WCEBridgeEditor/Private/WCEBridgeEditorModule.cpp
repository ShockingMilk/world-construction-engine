#include "Modules/ModuleManager.h"

#include "DesktopPlatformModule.h"
#include "IDesktopPlatform.h"
#include "IPythonScriptPlugin.h"
#include "PythonScriptTypes.h"

#include "Framework/Application/SlateApplication.h"
#include "Framework/Docking/TabManager.h"
#include "Widgets/Docking/SDockTab.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Text/STextBlock.h"

#include "ToolMenus.h"
#include "Misc/Paths.h"
#include "Misc/FileHelper.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

#define LOCTEXT_NAMESPACE "WCEBridgeEditor"

class FWCEBridgeEditorModule : public IModuleInterface
{
public:
    virtual void StartupModule() override
    {
        FGlobalTabmanager::Get()->RegisterNomadTabSpawner(
            TabName,
            FOnSpawnTab::CreateRaw(this, &FWCEBridgeEditorModule::SpawnPanel)
        )
        .SetDisplayName(LOCTEXT("TabTitle", "WCEBridge"))
        .SetTooltipText(
            LOCTEXT(
                "TabTooltip",
                "Import WCE exchanges and capture Unreal results."
            )
        );

        UToolMenus::RegisterStartupCallback(
            FSimpleMulticastDelegate::FDelegate::CreateRaw(
                this,
                &FWCEBridgeEditorModule::RegisterMenus
            )
        );
    }

    virtual void ShutdownModule() override
    {
        UToolMenus::UnRegisterStartupCallback(this);
        UToolMenus::UnregisterOwner(this);
        FGlobalTabmanager::Get()->UnregisterNomadTabSpawner(TabName);
        ExchangePathBox.Reset();
        ResultPathBox.Reset();
        StatusText.Reset();
    }

private:
    static const FName TabName;

    FString ExchangePath;
    FString ResultPath;
    FString LastDirectory = FPaths::ProjectDir();

    TSharedPtr<SEditableTextBox> ExchangePathBox;
    TSharedPtr<SEditableTextBox> ResultPathBox;
    TSharedPtr<STextBlock> StatusText;

    void RegisterMenus()
    {
        FToolMenuOwnerScoped OwnerScoped(this);
        UToolMenu* Menu =
            UToolMenus::Get()->ExtendMenu("LevelEditor.MainMenu.Window");
        if (!Menu)
        {
            return;
        }

        FToolMenuSection& Section = Menu->FindOrAddSection("WCEBridge");
        Section.AddMenuEntry(
            "WCEBridge.OpenPanel",
            LOCTEXT("OpenPanelLabel", "WCEBridge"),
            LOCTEXT(
                "OpenPanelTooltip",
                "Open the World Construction Engine bridge panel."
            ),
            FSlateIcon(),
            FUIAction(
                FExecuteAction::CreateRaw(
                    this,
                    &FWCEBridgeEditorModule::OpenPanel
                )
            )
        );
    }

    void OpenPanel()
    {
        FGlobalTabmanager::Get()->TryInvokeTab(TabName);
    }

    TSharedRef<SDockTab> SpawnPanel(const FSpawnTabArgs& Args)
    {
        return SNew(SDockTab)
            .TabRole(ETabRole::NomadTab)
            [
                BuildPanel()
            ];
    }

    TSharedRef<SWidget> BuildPanel()
    {
        return SNew(SBorder)
            .Padding(12.0f)
            [
                SNew(SVerticalBox)

                + SVerticalBox::Slot()
                .AutoHeight()
                .Padding(0.0f, 0.0f, 0.0f, 8.0f)
                [
                    SNew(STextBlock)
                    .Text(LOCTEXT(
                        "PanelHeading",
                        "World Construction Engine"
                    ))
                ]

                + SVerticalBox::Slot()
                .AutoHeight()
                .Padding(0.0f, 0.0f, 0.0f, 4.0f)
                [
                    SNew(STextBlock)
                    .Text(LOCTEXT(
                        "ExchangeLabel",
                        "WCE exchange document"
                    ))
                ]

                + SVerticalBox::Slot()
                .AutoHeight()
                .Padding(0.0f, 0.0f, 0.0f, 12.0f)
                [
                    SNew(SHorizontalBox)

                    + SHorizontalBox::Slot()
                    .FillWidth(1.0f)
                    [
                        SAssignNew(ExchangePathBox, SEditableTextBox)
                        .HintText(LOCTEXT(
                            "ExchangeHint",
                            "Select unreal-exchange.json"
                        ))
                        .Text_Lambda([this]()
                        {
                            return FText::FromString(ExchangePath);
                        })
                        .OnTextChanged_Lambda([this](const FText& Text)
                        {
                            ExchangePath = Text.ToString();
                        })
                    ]

                    + SHorizontalBox::Slot()
                    .AutoWidth()
                    .Padding(6.0f, 0.0f, 0.0f, 0.0f)
                    [
                        SNew(SButton)
                        .Text(LOCTEXT("BrowseExchange", "Browse..."))
                        .OnClicked_Raw(
                            this,
                            &FWCEBridgeEditorModule::ChooseExchange
                        )
                    ]
                ]

                + SVerticalBox::Slot()
                .AutoHeight()
                .Padding(0.0f, 0.0f, 0.0f, 4.0f)
                [
                    SNew(STextBlock)
                    .Text(LOCTEXT(
                        "ResultLabel",
                        "Result manifest destination"
                    ))
                ]

                + SVerticalBox::Slot()
                .AutoHeight()
                .Padding(0.0f, 0.0f, 0.0f, 12.0f)
                [
                    SNew(SHorizontalBox)

                    + SHorizontalBox::Slot()
                    .FillWidth(1.0f)
                    [
                        SAssignNew(ResultPathBox, SEditableTextBox)
                        .HintText(LOCTEXT(
                            "ResultHint",
                            "Choose a new result JSON file"
                        ))
                        .Text_Lambda([this]()
                        {
                            return FText::FromString(ResultPath);
                        })
                        .OnTextChanged_Lambda([this](const FText& Text)
                        {
                            ResultPath = Text.ToString();
                        })
                    ]

                    + SHorizontalBox::Slot()
                    .AutoWidth()
                    .Padding(6.0f, 0.0f, 0.0f, 0.0f)
                    [
                        SNew(SButton)
                        .Text(LOCTEXT("BrowseResult", "Save As..."))
                        .OnClicked_Raw(
                            this,
                            &FWCEBridgeEditorModule::ChooseResult
                        )
                    ]
                ]

                + SVerticalBox::Slot()
                .AutoHeight()
                .Padding(0.0f, 0.0f, 0.0f, 8.0f)
                [
                    SNew(SButton)
                    .Text(LOCTEXT(
                        "ImportButton",
                        "Import Exchange & Generate Regions"
                    ))
                    .OnClicked_Raw(
                        this,
                        &FWCEBridgeEditorModule::ImportExchange
                    )
                ]

                + SVerticalBox::Slot()
                .AutoHeight()
                .Padding(0.0f, 0.0f, 0.0f, 12.0f)
                [
                    SNew(SButton)
                    .Text(LOCTEXT(
                        "CaptureButton",
                        "Capture Existing Region Actors"
                    ))
                    .OnClicked_Raw(
                        this,
                        &FWCEBridgeEditorModule::CaptureActors
                    )
                ]

                + SVerticalBox::Slot()
                .AutoHeight()
                .Padding(0.0f, 4.0f, 0.0f, 0.0f)
                [
                    SNew(STextBlock)
                    .Text(LOCTEXT("SafetyHeading", "Safety"))
                ]

                + SVerticalBox::Slot()
                .AutoHeight()
                .Padding(0.0f, 0.0f, 0.0f, 8.0f)
                [
                    SNew(STextBlock)
                    .AutoWrapText(true)
                    .Text(LOCTEXT(
                        "SafetyText",
                        "Import creates actors in the currently active persistent "
                        "level. It does not automatically save the level. "
                        "Capture is read-only. Existing actors and result files "
                        "are never overwritten."
                    ))
                ]

                + SVerticalBox::Slot()
                .AutoHeight()
                [
                    SAssignNew(StatusText, STextBlock)
                    .AutoWrapText(true)
                    .Text(LOCTEXT(
                        "ReadyStatus",
                        "Ready. Select an exchange and result destination."
                    ))
                ]
            ];
    }

    void SetStatus(const FString& Message)
    {
        if (StatusText.IsValid())
        {
            StatusText->SetText(FText::FromString(Message));
        }
    }

    void SetExchangePath(const FString& Path)
    {
        ExchangePath = Path;
        if (ExchangePathBox.IsValid())
        {
            ExchangePathBox->SetText(FText::FromString(ExchangePath));
        }
    }

    void SetResultPath(const FString& Path)
    {
        ResultPath = Path;
        if (ResultPathBox.IsValid())
        {
            ResultPathBox->SetText(FText::FromString(ResultPath));
        }
    }

    void* GetDialogParentWindow() const
    {
        if (FSlateApplication::IsInitialized())
        {
            return const_cast<void*>(
                FSlateApplication::Get()
                    .FindBestParentWindowHandleForDialogs(nullptr));
        }
        return nullptr;
    }

    FReply ChooseExchange()
    {
        IDesktopPlatform* DesktopPlatform = FDesktopPlatformModule::Get();
        if (!DesktopPlatform)
        {
            SetStatus(TEXT("The Unreal Desktop Platform service is unavailable."));
            return FReply::Handled();
        }

        TArray<FString> SelectedFiles;
        const bool bSelected = DesktopPlatform->OpenFileDialog(
            GetDialogParentWindow(),
            TEXT("Select WCE Unreal Exchange"),
            LastDirectory,
            TEXT(""),
            TEXT("WCE Exchange (*.json)|*.json|JSON Files (*.json)|*.json"),
            EFileDialogFlags::None,
            SelectedFiles
        );

        if (bSelected && SelectedFiles.Num() > 0)
        {
            SetExchangePath(SelectedFiles[0]);
            LastDirectory = FPaths::GetPath(SelectedFiles[0]);

            if (ResultPath.IsEmpty())
            {
                SetResultPath(
                    LastDirectory / TEXT("unreal-result.json")
                );
            }
            SetStatus(TEXT("Exchange selected."));
        }

        return FReply::Handled();
    }

    FReply ChooseResult()
    {
        IDesktopPlatform* DesktopPlatform = FDesktopPlatformModule::Get();
        if (!DesktopPlatform)
        {
            SetStatus(TEXT("The Unreal Desktop Platform service is unavailable."));
            return FReply::Handled();
        }

        TArray<FString> SelectedFiles;
        FString DefaultDirectory = LastDirectory;
        FString DefaultFile = TEXT("unreal-result.json");

        if (!ResultPath.IsEmpty())
        {
            DefaultDirectory = FPaths::GetPath(ResultPath);
            DefaultFile = FPaths::GetCleanFilename(ResultPath);
        }

        const bool bSelected = DesktopPlatform->SaveFileDialog(
            GetDialogParentWindow(),
            TEXT("Choose WCE Result Manifest Destination"),
            DefaultDirectory,
            DefaultFile,
            TEXT("JSON Files (*.json)|*.json"),
            EFileDialogFlags::None,
            SelectedFiles
        );

        if (bSelected && SelectedFiles.Num() > 0)
        {
            SetResultPath(SelectedFiles[0]);
            LastDirectory = FPaths::GetPath(SelectedFiles[0]);
            SetStatus(TEXT("Result destination selected."));
        }

        return FReply::Handled();
    }

    static FString PythonStringLiteral(const FString& Value)
    {
        FString Escaped;
        for (const TCHAR Character : Value)
        {
            switch (Character)
            {
                case TEXT('\\'):
                    Escaped += TEXT("\\\\");
                    break;
                case TEXT('\''):
                    Escaped += TEXT("\\'");
                    break;
                case TEXT('\n'):
                    Escaped += TEXT("\\n");
                    break;
                case TEXT('\r'):
                    Escaped += TEXT("\\r");
                    break;
                case TEXT('\t'):
                    Escaped += TEXT("\\t");
                    break;
                case TEXT('\b'):
                    Escaped += TEXT("\\b");
                    break;
                case TEXT('\f'):
                    Escaped += TEXT("\\f");
                    break;
                default:
                    if (Character < 0x20)
                    {
                        Escaped += FString::Printf(
                            TEXT("\\x%02x"),
                            static_cast<unsigned int>(Character)
                        );
                    }
                    else
                    {
                        Escaped.AppendChar(Character);
                    }
                    break;
            }
        }
        return TEXT("'") + Escaped + TEXT("'");
    }

    bool VerifyResultManifest(
        const FString& ManifestPath,
        int32& OutActorCount,
        FString& OutError
    ) const
    {
        OutActorCount = 0;

        if (!FPaths::FileExists(ManifestPath))
        {
            OutError = TEXT("Python returned success, but the result manifest was not found.");
            return false;
        }

        FString ManifestContents;
        if (!FFileHelper::LoadFileToString(ManifestContents, *ManifestPath))
        {
            OutError = TEXT("The result manifest exists but could not be read.");
            return false;
        }

        TSharedPtr<FJsonObject> Manifest;
        const TSharedRef<TJsonReader<>> Reader =
            TJsonReaderFactory<>::Create(ManifestContents);

        if (!FJsonSerializer::Deserialize(Reader, Manifest) || !Manifest.IsValid())
        {
            OutError = TEXT("The result manifest is not valid JSON.");
            return false;
        }

        FString FormatId;
        FString FormatVersion;
        FString ResultId;
        const TArray<TSharedPtr<FJsonValue>>* GeneratedActors = nullptr;

        if (!Manifest->TryGetStringField(TEXT("format_id"), FormatId)
            || FormatId != TEXT("wce.unreal.result"))
        {
            OutError = TEXT("The result manifest has an unexpected format identifier.");
            return false;
        }

        if (!Manifest->TryGetStringField(TEXT("format_version"), FormatVersion)
            || FormatVersion != TEXT("1.0.0"))
        {
            OutError = TEXT("The result manifest has an unsupported format version.");
            return false;
        }

        if (!Manifest->TryGetStringField(TEXT("result_id"), ResultId)
            || ResultId.Len() != 64)
        {
            OutError = TEXT("The result manifest is missing a valid result identity.");
            return false;
        }

        if (!Manifest->TryGetArrayField(TEXT("generated_actors"), GeneratedActors)
            || GeneratedActors == nullptr)
        {
            OutError = TEXT("The result manifest is missing its generated actor list.");
            return false;
        }

        FString LevelPackage;
        if (!Manifest->TryGetStringField(TEXT("level_package"), LevelPackage)
            || !LevelPackage.StartsWith(TEXT("/")))
        {
            OutError = TEXT("The result manifest has an invalid Unreal level identity.");
            return false;
        }

        OutActorCount = GeneratedActors->Num();
        return true;
    }

    FReply ExecuteBridgeOperation(
        const FString& FunctionName,
        const FString& SuccessMessage
    )
    {
        ExchangePath.TrimStartAndEndInline();
        ResultPath.TrimStartAndEndInline();

        if (ExchangePath.IsEmpty())
        {
            SetStatus(TEXT("Select an existing WCE exchange JSON file."));
            return FReply::Handled();
        }

        if (ResultPath.IsEmpty())
        {
            SetStatus(TEXT("Choose a result manifest destination."));
            return FReply::Handled();
        }

        ExchangePath = FPaths::ConvertRelativePathToFull(ExchangePath);
        ResultPath = FPaths::ConvertRelativePathToFull(ResultPath);

        if (!FPaths::FileExists(ExchangePath))
        {
            SetStatus(TEXT("The selected WCE exchange file does not exist."));
            return FReply::Handled();
        }

        if (!FPaths::GetExtension(ExchangePath).Equals(
                TEXT("json"),
                ESearchCase::IgnoreCase
            ))
        {
            SetStatus(TEXT("The selected exchange file must have a .json extension."));
            return FReply::Handled();
        }

        if (!FPaths::GetExtension(ResultPath).Equals(
                TEXT("json"),
                ESearchCase::IgnoreCase
            ))
        {
            SetStatus(TEXT("The result destination must have a .json extension."));
            return FReply::Handled();
        }

        if (FPaths::FileExists(ResultPath))
        {
            SetStatus(
                TEXT("The result file already exists. Choose a new destination.")
            );
            return FReply::Handled();
        }

        IPythonScriptPlugin* PythonPlugin = IPythonScriptPlugin::Get();
        if (!PythonPlugin || !PythonPlugin->IsPythonInitialized())
        {
            SetStatus(
                TEXT("Unreal Python is unavailable. Enable Python Editor Script Plugin.")
            );
            return FReply::Handled();
        }

        FPythonCommandEx PythonCommand;
        PythonCommand.Command = FString::Printf(
            TEXT(
                "__import__('json').dumps({'result_path': "
                "__import__('wcebridge').%s(%s, %s)})"
            ),
            *FunctionName,
            *PythonStringLiteral(ExchangePath),
            *PythonStringLiteral(ResultPath)
        );
        PythonCommand.ExecutionMode = EPythonCommandExecutionMode::EvaluateStatement;

        if (!PythonPlugin->ExecPythonCommandEx(PythonCommand))
        {
            FString ErrorDetail = PythonCommand.CommandResult;
            if (ErrorDetail.IsEmpty())
            {
                ErrorDetail = TEXT("See the Unreal Output Log for the Python exception.");
            }
            else
            {
                ErrorDetail = ErrorDetail.Left(700);
            }

            SetStatus(
                TEXT("WCEBridge operation failed. ") + ErrorDetail
            );
            return FReply::Handled();
        }

        TSharedPtr<FJsonObject> CommandResult;
        const TSharedRef<TJsonReader<>> ResultReader =
            TJsonReaderFactory<>::Create(PythonCommand.CommandResult);

        if (!FJsonSerializer::Deserialize(ResultReader, CommandResult)
            || !CommandResult.IsValid())
        {
            SetStatus(
                TEXT("Python completed, but the bridge did not return a readable result path. ")
                TEXT("Check the Unreal Output Log and result destination.")
            );
            return FReply::Handled();
        }

        FString ManifestPath;
        if (!CommandResult->TryGetStringField(TEXT("result_path"), ManifestPath)
            || ManifestPath.IsEmpty())
        {
            SetStatus(TEXT("Python completed without returning a result manifest path."));
            return FReply::Handled();
        }

        int32 ActorCount = 0;
        FString VerificationError;
        if (!VerifyResultManifest(ManifestPath, ActorCount, VerificationError))
        {
            SetStatus(
                TEXT("The bridge operation returned, but result verification failed: ")
                + VerificationError
                + TEXT(" Inspect the level and Output Log before continuing.")
            );
            return FReply::Handled();
        }

        SetStatus(
            SuccessMessage
            + FString::Printf(
                TEXT(" Verified %d actor record(s). Result: %s"),
                ActorCount,
                *ManifestPath
            )
        );

        return FReply::Handled();
    }

    FReply ImportExchange()
    {
        return ExecuteBridgeOperation(
            TEXT("import_exchange"),
            TEXT(
                "Import completed. Review the generated actors and save the "
                "Unreal level when you are satisfied."
            )
        );
    }

    FReply CaptureActors()
    {
        return ExecuteBridgeOperation(
            TEXT("capture_result_from_existing_actors"),
            TEXT("Capture completed. The active Unreal level was not modified.")
        );
    }
};

const FName FWCEBridgeEditorModule::TabName(TEXT("WCEBridge"));

IMPLEMENT_MODULE(FWCEBridgeEditorModule, WCEBridgeEditor)

#undef LOCTEXT_NAMESPACE
