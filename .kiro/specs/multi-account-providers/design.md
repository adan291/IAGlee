# Design Document: Multi-Account Providers

## Overview

This design transforms the AI Workspace Manager from a single-active-provider architecture into a true multi-account workspace. Currently, the `ProviderRegistry` maintains a single "active" provider per type (email, storage, auth) and routes all requests to it. The new architecture allows all registered providers to be connected simultaneously, with credential resolution driven by request parameters rather than a global switch.

The key architectural shift is from **"switch between providers"** to **"query across providers"**. The registry evolves from a selector into a connection manager, the credential resolver becomes provider-aware, and all API endpoints gain a `provider` query parameter for scoping or aggregation.

### Design Decisions

1. **Query-parameter routing over path-segment routing**: Using `?provider=google` rather than `/google/emails` keeps existing endpoint paths stable and allows omitting the parameter for aggregation mode.
2. **Fail-closed aggregation for email/storage reads**: When aggregating across all providers and one is disconnected, return 401 rather than partial results — this prevents users from unknowingly missing data.
3. **Fail-open for agent execution**: Agents operating across providers report partial results with failure details, since agent tasks are action-oriented and partial completion is still valuable.
4. **SQLite token table keyed by provider**: Reuse the existing `cache.db` with schema migration to key tokens by provider identifier instead of a generic `user_id`.

## Architecture

```mermaid
graph TB
    subgraph Frontend
        Dashboard[Unified Dashboard]
        Filter[Provider Filter Control]
        ConnPanel[Connections Panel]
    end

    subgraph API Layer
        EmailEP[Email Endpoints]
        StorageEP[Storage Endpoints]
        AgentEP[Agent Endpoints]
        AuthEP[Auth Endpoints]
        StatusEP[Status Endpoint]
    end

    subgraph Core
        CR[CredentialResolver]
        CM[ConnectionManager]
        AR[AccountRegistry]
    end

    subgraph Providers
        GP[Google Provider]
        MP[Microsoft Provider]
    end

    subgraph Persistence
        TokenStore[(Token Store - SQLite)]
        EmailCache[(Email Cache)]
        ClassCache[(Classifications)]
    end

    Dashboard --> Filter
    Filter --> EmailEP
    Filter --> StorageEP
    ConnPanel --> AuthEP
    ConnPanel --> StatusEP

    EmailEP --> CR
    StorageEP --> CR
    AgentEP --> CR
    AuthEP --> CM

    CR --> AR
    CR --> TokenStore
    CM --> AR
    CM --> TokenStore

    AR --> GP
    AR --> MP

    EmailEP --> EmailCache
    EmailEP --> ClassCache
```

### Request Flow (Provider-Scoped)

```mermaid
sequenceDiagram
    participant Client
    participant Router
    participant CredentialResolver
    participant TokenStore
    participant Provider

    Client->>Router: GET /gmail/emails?provider=google
    Router->>CredentialResolver: resolve("google")
    CredentialResolver->>TokenStore: load_token("google")
    TokenStore-->>CredentialResolver: token_data
    CredentialResolver-->>Router: AuthCredentials
    Router->>Provider: list_emails(credentials)
    Provider-->>Router: emails[]
    Router-->>Client: {status: "ok", data: [...]}
```

### Request Flow (Aggregated)

```mermaid
sequenceDiagram
    participant Client
    participant Router
    participant CredentialResolver
    participant TokenStore
    participant GmailProvider
    participant OutlookProvider

    Client->>Router: GET /gmail/emails (no provider param)
    Router->>CredentialResolver: resolve_all("email")
    CredentialResolver->>TokenStore: load all email provider tokens
    TokenStore-->>CredentialResolver: {google: token, microsoft: token}
    alt Any provider disconnected
        CredentialResolver-->>Router: Error: PROVIDER_NOT_CONNECTED
        Router-->>Client: 401 {code: "PROVIDER_NOT_CONNECTED"}
    else All connected
        Router->>GmailProvider: list_emails(google_creds)
        Router->>OutlookProvider: list_emails(ms_creds)
        GmailProvider-->>Router: google_emails[]
        OutlookProvider-->>Router: ms_emails[]
        Router->>Router: merge + sort by date desc
        Router-->>Client: {status: "ok", data: [...]}
    end
```

## Components and Interfaces

### 1. CredentialResolver (app/providers/credential_resolver.py)

Replaces the current `get_creds()` dependency with a provider-aware resolver.

```python
from dataclasses import dataclass
from typing import Optional
from app.providers.base import AuthCredentials

@dataclass
class ResolvedCredentials:
    """Credentials resolved for a specific provider."""
    provider_id: str
    credentials: AuthCredentials
    is_expired: bool = False

class CredentialResolver:
    """Resuelve credenciales OAuth por Provider_Identifier."""

    def resolve(self, provider_id: str) -> ResolvedCredentials:
        """Resuelve credenciales para un proveedor específico.
        
        Raises ProviderNotConnectedError si el proveedor no tiene token.
        """
        ...

    def resolve_all(self, provider_type: str) -> list[ResolvedCredentials]:
        """Resuelve credenciales para todos los proveedores conectados de un tipo.
        
        Args:
            provider_type: "email" o "storage"
        
        Raises ProviderNotConnectedError si algún proveedor registrado no está conectado.
        """
        ...

    def refresh_if_expired(self, provider_id: str) -> ResolvedCredentials:
        """Intenta refrescar un token expirado. Marca como desconectado si falla."""
        ...
```

### 2. ConnectionManager (app/providers/connection_manager.py)

Manages the lifecycle of provider connections.

```python
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass
class ConnectionState:
    """Estado de conexión de un proveedor."""
    provider_id: str
    connected: bool
    last_verified: Optional[datetime] = None
    requires_reauth: bool = False
    error: Optional[str] = None

class ConnectionManager:
    """Gestiona el ciclo de vida de conexiones de proveedores."""

    def connect(self, provider_id: str, token_data: dict) -> ConnectionState:
        """Conecta un proveedor almacenando sus credenciales.
        
        No afecta las conexiones de otros proveedores.
        """
        ...

    def disconnect(self, provider_id: str) -> bool:
        """Desconecta un proveedor eliminando sus credenciales.
        
        No afecta las conexiones de otros proveedores.
        """
        ...

    def get_status(self, provider_id: str) -> ConnectionState:
        """Obtiene el estado de conexión de un proveedor."""
        ...

    def get_all_statuses(self) -> dict[str, ConnectionState]:
        """Obtiene el estado de todos los proveedores registrados."""
        ...

    def mark_disconnected(self, provider_id: str, error: str) -> None:
        """Marca un proveedor como desconectado tras un fallo de refresh."""
        ...
```

### 3. AccountRegistry (Enhanced ProviderRegistry)

Evolves the existing `ProviderRegistry` to track connection states alongside provider instances.

```python
class AccountRegistry:
    """Registry mejorado que soporta múltiples proveedores conectados simultáneamente."""

    def get_connected_email_providers(self) -> list[tuple[str, EmailProvider]]:
        """Retorna todos los proveedores de email conectados."""
        ...

    def get_connected_storage_providers(self) -> list[tuple[str, StorageProvider]]:
        """Retorna todos los proveedores de storage conectados."""
        ...

    def is_connected(self, provider_id: str) -> bool:
        """Verifica si un proveedor está conectado."""
        ...
```

### 4. MultiProviderEmailService (app/services/multi_email.py)

Orchestrates email operations across multiple providers.

```python
class MultiProviderEmailService:
    """Servicio de email multi-proveedor."""

    def list_emails(
        self, provider: Optional[str] = None, query: str = "",
        max_results: int = 20, page_token: str = ""
    ) -> dict:
        """Lista emails de un proveedor específico o de todos.
        
        Si provider es None, agrega de todos los conectados (sorted by date desc).
        Si algún proveedor no está conectado, lanza ProviderNotConnectedError.
        """
        ...

    def get_email(self, provider: str, msg_id: str) -> dict:
        """Obtiene un email específico (requiere provider explícito)."""
        ...
```

### 5. MultiProviderStorageService (app/services/multi_storage.py)

Orchestrates storage operations across multiple providers.

```python
class MultiProviderStorageService:
    """Servicio de storage multi-proveedor."""

    def list_files(
        self, provider: Optional[str] = None, query: str = "",
        max_results: int = 50
    ) -> list[dict]:
        """Lista archivos de un proveedor específico o de todos."""
        ...

    def move_file(self, provider: str, file_id: str, new_parent_id: str) -> bool:
        """Mueve un archivo (requiere provider explícito)."""
        ...

    def delete_file(self, provider: str, file_id: str) -> bool:
        """Elimina un archivo (requiere provider explícito)."""
        ...
```

### 6. MultiProviderAgent (app/agents/multi_provider_agent.py)

Agent that executes tasks across multiple providers.

```python
from app.agents.base_agent import BaseAgent, AgentResult

class MultiProviderAgent(BaseAgent):
    """Agente que ejecuta tareas a través de múltiples proveedores."""

    name = "multi_provider"
    description = "Ejecuta tareas de email y storage a través de todos los proveedores conectados"

    def execute(self, task: str, params: dict | None = None) -> AgentResult:
        """Ejecuta una tarea en uno o todos los proveedores.
        
        Si params contiene 'provider', ejecuta solo en ese proveedor.
        Si no, ejecuta en todos los proveedores conectados del tipo relevante.
        Reporta resultados parciales si algún proveedor falla.
        """
        ...
```

### 7. Custom Exceptions (app/providers/exceptions.py)

```python
class ProviderNotConnectedError(Exception):
    """El proveedor solicitado no está conectado."""
    def __init__(self, provider_id: str):
        self.provider_id = provider_id
        super().__init__(f"Provider '{provider_id}' is not connected")

class TokenRefreshError(Exception):
    """Error al refrescar el token de un proveedor."""
    def __init__(self, provider_id: str, reason: str):
        self.provider_id = provider_id
        self.reason = reason
        super().__init__(f"Token refresh failed for '{provider_id}': {reason}")

class ProviderRequiredError(Exception):
    """Se requiere un provider explícito para operaciones de escritura."""
    def __init__(self, operation: str):
        self.operation = operation
        super().__init__(f"Explicit provider required for '{operation}' operation")
```

### 8. Updated API Endpoints

#### Email Endpoints (updated gmail router)

```python
@router.get("/emails")
def get_emails(
    provider: Optional[str] = Query(None, description="Provider filter: google, microsoft, or omit for all"),
    query: str = "",
    max_results: int = Query(default=20, le=100),
    page_token: str = ""
):
    """Lista correos de un proveedor específico o de todos los conectados."""
    ...
```

#### Storage Endpoints (updated drive router)

```python
@router.get("/files")
def get_files(
    provider: Optional[str] = Query(None, description="Provider filter"),
    query: str = "",
    max_results: int = Query(default=50, le=200)
):
    """Lista archivos de un proveedor específico o de todos."""
    ...

@router.post("/move")
def move_file(
    body: DriveMoveRequest,
    provider: str = Query(..., description="Provider is required for write operations")
):
    """Mueve un archivo (requiere provider explícito)."""
    ...
```

#### Auth/Status Endpoints

```python
@router.get("/auth/status")
def auth_status():
    """Retorna el estado de conexión de cada proveedor."""
    # Returns: {provider_id: {connected, provider_name, last_verified, requires_reauth}}
    ...
```

## Data Models

### Token Store Schema (SQLite Migration)

```sql
-- Migration: Add provider-keyed token storage
CREATE TABLE IF NOT EXISTS tokens_v2 (
    provider_id TEXT PRIMARY KEY,
    access_token TEXT NOT NULL,
    refresh_token TEXT,
    token_uri TEXT,
    client_id TEXT,
    client_secret TEXT,
    scopes TEXT,  -- JSON array
    provider_name TEXT NOT NULL,
    connected BOOLEAN DEFAULT 1,
    last_verified REAL,
    updated_at REAL NOT NULL
);

-- Migrate existing data
INSERT INTO tokens_v2 (provider_id, access_token, refresh_token, token_uri, client_id, client_secret, scopes, provider_name, updated_at)
SELECT 
    CASE WHEN user_id = 'default' THEN 'google' ELSE user_id END,
    json_extract(token_data, '$.token'),
    json_extract(token_data, '$.refresh_token'),
    json_extract(token_data, '$.token_uri'),
    json_extract(token_data, '$.client_id'),
    json_extract(token_data, '$.client_secret'),
    json_extract(token_data, '$.scopes'),
    CASE WHEN user_id = 'default' THEN 'google' ELSE user_id END,
    updated_at
FROM tokens;
```

### Email Cache Schema (Provider-Namespaced)

```sql
-- Email cache keys are now prefixed with provider_id
-- Key format: "{provider_id}:emails:{query}:{max_results}:{page_token}"
-- No schema change needed, just key convention change

-- Classifications table gets provider column
ALTER TABLE classifications ADD COLUMN provider_id TEXT DEFAULT 'google';
CREATE INDEX idx_classifications_provider ON classifications(provider_id);
```

### Response Models

```python
@dataclass
class EmailResponse:
    """Email response with provider attribution."""
    id: str
    subject: str
    sender: str
    to: list[str]
    date: str
    snippet: str
    labels: list[str]
    is_read: bool
    provider: str  # NEW: "google" or "microsoft"

@dataclass
class FileResponse:
    """File response with provider attribution."""
    id: str
    name: str
    mime_type: str
    size: int
    modified_at: str
    is_folder: bool
    provider: str  # NEW: "google" or "microsoft"

@dataclass
class ConnectionStatusResponse:
    """Connection status for a single provider."""
    provider_id: str
    provider_name: str
    connected: bool
    last_verified: Optional[str]  # ISO timestamp
    requires_reauth: bool

@dataclass
class AgentStepResult:
    """Agent step result with provider attribution."""
    action: str
    target: str
    result: str
    success: bool
    provider: str  # NEW: which provider this step executed against
    timestamp: str
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Connection Isolation

*For any* set of connected providers and any single provider being connected or disconnected (including connection failures), the connection state and stored tokens of all other providers SHALL remain unchanged.

**Validates: Requirements 1.2, 1.3, 1.5**

### Property 2: Token Storage Round-Trip

*For any* valid token data (containing access_token, refresh_token, token_uri, client_id, client_secret, scopes, and provider name), storing it in the Token_Store and then retrieving it by Provider_Identifier SHALL produce an equivalent token record with all fields preserved.

**Validates: Requirements 2.1, 1.4**

### Property 3: Token Refresh Isolation

*For any* set of providers where one provider's token is expired, refreshing (or failing to refresh) that token SHALL not modify the tokens or connection states of any other provider.

**Validates: Requirements 2.2, 2.3**

### Property 4: Credential Resolution Correctness

*For any* valid Provider_Identifier that has a stored token, the CredentialResolver SHALL return the credentials associated with exactly that provider, and for any Provider_Identifier without a stored token, it SHALL raise ProviderNotConnectedError.

**Validates: Requirements 2.4, 3.4, 4.4**

### Property 5: Provider Filter Returns Only Specified Provider's Data

*For any* email or file response returned when a provider query parameter is specified, the "provider" field of every item in the response SHALL equal the specified provider identifier.

**Validates: Requirements 3.1, 4.1**

### Property 6: Aggregated Results Contain All Providers

*For any* set of connected providers, when no provider filter is specified, the aggregated response SHALL contain items from every connected provider of the relevant type.

**Validates: Requirements 3.2, 4.2**

### Property 7: Aggregated Email Sort Order

*For any* set of emails from multiple providers, the merged aggregated result SHALL be sorted by date in descending order (newest first).

**Validates: Requirements 3.5**

### Property 8: Provider Attribution in Responses

*For any* email response object, file response object, or agent step result, the object SHALL contain a non-empty "provider" field identifying the source provider.

**Validates: Requirements 3.3, 4.3, 6.5**

### Property 9: Write Operations Require Explicit Provider

*For any* storage write operation (move, rename, delete) submitted without an explicit provider parameter, the system SHALL reject the request with an appropriate error.

**Validates: Requirements 4.5**

### Property 10: Agent Multi-Provider Execution with Partial Failure

*For any* agent task executed without a provider parameter across N connected providers where K providers fail (0 ≤ K < N), the agent SHALL return results from the (N-K) successful providers along with failure details for the K failed providers.

**Validates: Requirements 6.1, 6.3, 6.4**

### Property 11: Agent Provider-Scoped Execution

*For any* agent task executed with a specific provider parameter, the agent SHALL execute only against that provider and all step results SHALL reference only that provider.

**Validates: Requirements 6.2**

### Property 12: Connection Status Reflects True State

*For any* combination of provider connection states (connected, expired-refreshable, expired-not-refreshable), the /auth/status and /connections endpoints SHALL accurately report the true state of each provider independently.

**Validates: Requirements 7.1, 7.2, 7.5**

### Property 13: Cache Namespace Isolation

*For any* two distinct Provider_Identifiers, cache operations (store, retrieve, invalidate) for one provider SHALL never affect the cached data of the other provider.

**Validates: Requirements 8.1, 8.2, 8.3**

### Property 14: Token Uniqueness Per Provider

*For any* Provider_Identifier, storing new credentials SHALL replace (not duplicate) any existing credentials for that same provider, ensuring exactly one credential set per provider at all times.

**Validates: Requirements 8.5**

### Property 15: Classification Provider Association

*For any* email classification stored in the system, it SHALL be associated with exactly one Provider_Identifier, and querying classifications by provider SHALL return only classifications from that provider.

**Validates: Requirements 8.4**

## Error Handling

### Error Response Format

All errors follow the existing API convention:

```python
{"status": "error", "detail": "...", "code": "ERROR_CODE"}
```

### Error Codes

| Code | HTTP Status | Condition |
|------|-------------|-----------|
| `PROVIDER_NOT_CONNECTED` | 401 | Requested provider has no valid token |
| `PROVIDER_REQUIRED` | 400 | Write operation missing explicit provider parameter |
| `TOKEN_REFRESH_FAILED` | 401 | Token refresh attempt failed |
| `PROVIDER_NOT_FOUND` | 404 | Provider identifier not recognized |
| `PARTIAL_FAILURE` | 207 | Agent multi-provider execution had partial failures |

### Error Handling Strategy

1. **Connection failures during OAuth**: If connecting a new provider fails mid-flow, the `ConnectionManager.connect()` method uses a try/except that ensures no existing tokens are modified. The new token is only written on full success.

2. **Token refresh failures**: On first refresh failure, the provider is immediately marked as disconnected (`connected=False, requires_reauth=True`). Other providers continue operating normally.

3. **Aggregation with disconnected provider**: Email and storage endpoints in aggregation mode (no provider param) check all registered providers' connection status before making any API calls. If any is disconnected, return 401 immediately.

4. **Agent partial failures**: The `MultiProviderAgent` wraps each provider's execution in a try/except. Failures are captured in the result with `success=False` and the error detail. The agent continues executing for remaining providers.

5. **Write operation without provider**: Storage write endpoints validate the `provider` parameter is present before any operation. Missing provider returns 400 with `PROVIDER_REQUIRED`.

## Testing Strategy

### Property-Based Testing (Hypothesis)

This feature is well-suited for property-based testing because:
- The core logic involves data isolation, filtering, and aggregation — pure functions with clear input/output behavior
- Universal properties hold across a wide input space (any combination of providers, tokens, emails)
- The token store and cache operations are deterministic given inputs

**Library**: Hypothesis (already used in the project — `.hypothesis/` directory exists)

**Configuration**:
- Minimum 100 iterations per property test
- Each property test references its design document property
- Tag format: `Feature: multi-account-providers, Property {number}: {property_text}`

**Property tests to implement**:
- Token storage round-trip (Property 2)
- Connection isolation (Property 1)
- Token refresh isolation (Property 3)
- Credential resolution correctness (Property 4)
- Provider filter correctness (Property 5)
- Aggregated sort order (Property 7)
- Provider attribution (Property 8)
- Write operation validation (Property 9)
- Cache namespace isolation (Property 13)
- Token uniqueness (Property 14)

### Unit Tests (Example-Based)

- OAuth callback preserves existing connections (specific scenarios for 1.2, 1.3)
- Aggregation returns 401 when one provider disconnected (3.6)
- Frontend filter defaults to "All" (5.6)
- Status endpoint reports `requires_reauth` for expired non-refreshable tokens (7.4)
- Agent partial failure includes error details in response (6.4 specific scenario)

### Integration Tests

- Full OAuth flow for Google + Microsoft simultaneous connection
- End-to-end email aggregation with real provider adapters (mocked HTTP)
- Agent execution across both providers with one failing mid-task
- Cache invalidation for one provider while other provider's cache remains warm
- Database migration from `tokens` to `tokens_v2` preserves existing data

### Frontend Tests

- ConnectionsPanel renders independent connect/disconnect buttons (5.4)
- Provider filter control shows correct options (5.1)
- Provider badges render on email/file items (5.5)
- "All" view shows data from multiple providers (5.2)
- Specific provider view filters correctly (5.3)
