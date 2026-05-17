from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ImageRegistry(_Base):
    id: str | None = None
    description: str | None = None
    authenticationType: str | None = None
    apiUrl: str | None = None
    enabled: bool | None = None
    additionalConditions: list[Any] = Field(default_factory=list)
    alwaysPullTags: list[str] = Field(default_factory=list)
    neverPullTags: list[str] = Field(default_factory=list)
    accessToken: str | None = None
    accessKey: str | None = None
    clientSecret: str | None = None


class LdapSettings(_Base):
    id: str | None = None
    enabled: bool | None = None
    name: str | None = None
    serverUrl: str | None = None
    baseDn: str | None = None
    baseSchema: str | None = None
    bindUser: str | None = None
    bindPassword: str | None = None
    certValidationType: str | None = None
    groupFilter: str | None = None
    rootCert: str | None = None


class SSOSettings(_Base):
    id: str | None = None
    enabled: bool | None = None
    protocol: str | None = None
    url: str | None = None
    clientId: str | None = None
    clientSecret: str | None = None
    serverCertificate: str | None = None


class LLMIntegration(_Base):
    id: str | None = None
    type: str | None = None
    baseUrl: str | None = None
    apiKey: str | None = None
    authType: str | None = None
    model: str | None = None
    eulaAccept: bool | None = None


class AgentGroup(_Base):
    id: str | None = None
    groupName: str | None = None
    agentType: str | None = None
    description: str | None = None
    deploymentToken: str | None = None
    containerLifecycleEnabled: bool | None = None
    fileOperationsEnabled: bool | None = None
    hostLoginEnabled: bool | None = None
    fileThreatProtectionEnabled: bool | None = None


class ScannerPolicy(_Base):
    id: str | None = None
    name: str | None = None
    description: str | None = None
    enabled: bool | None = None
    useMalware: bool | None = None
    useVulnerability: bool | None = None
    useMisconfiguration: bool | None = None
    systemScopes: list[Any] = Field(default_factory=list)


class AssurancePolicy(_Base):
    id: str | None = None
    name: str | None = None
    description: str | None = None
    enabled: bool | None = None
    enableVulnerabilitySeverity: bool | None = None
    enableMalwareControl: bool | None = None
    failCICDStep: bool | None = None
    systemScopes: list[Any] = Field(default_factory=list)


class RuntimeProfile(_Base):
    id: str | None = None
    name: str | None = None
    description: str | None = None
    systemScopes: list[Any] = Field(default_factory=list)
    containerExecutablesRules: list[Any] = Field(default_factory=list)
    egressConnectionsRules: list[Any] = Field(default_factory=list)
    ingressConnectionsRules: list[Any] = Field(default_factory=list)
    fileOperationsRules: list[Any] = Field(default_factory=list)


class RuntimePolicy(_Base):
    id: str | None = None
    name: str | None = None
    description: str | None = None
    enabled: bool | None = None
    enforcementMode: str | None = None
    runtimeProfileMatchBlocks: list[Any] = Field(default_factory=list)


class ResponsePolicy(_Base):
    id: str | None = None
    name: str | None = None
    description: str | None = None
    enabled: bool | None = None
    trigger: str | None = None
    policyConditions: list[Any] = Field(default_factory=list)
    notificationSettingsIds: list[str] = Field(default_factory=list)
    systemScopes: list[Any] = Field(default_factory=list)


class ScannerPriority(_Base):
    jobSwitchingMode: str | None = None
    controls: list[Any] = Field(default_factory=list)


class ReportsStorageConfig(_Base):
    rotate_by_days: bool | None = None
    rotate_by_quota: bool | None = None
    retention_days: int | None = None
    rotation_period_hours: int | None = None
    quota_percent: int | None = None
    retention_quota_rotate_percent: int | None = None
