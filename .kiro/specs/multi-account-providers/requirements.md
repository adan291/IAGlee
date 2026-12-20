# Requirements Document

## Introduction

This feature enables the AI Workspace Manager to support multiple email and storage providers connected simultaneously. Currently, the application supports Google and Microsoft providers but operates in a "one or the other" mode via a global active provider switch. This feature transforms the architecture into a true multi-account workspace where users can connect Gmail AND Outlook, Google Drive AND OneDrive at the same time, viewing and managing data from all providers through a unified dashboard.

## Glossary

- **Account_Registry**: The enhanced ProviderRegistry that tracks multiple simultaneous provider connections with independent credentials per provider
- **Provider_Identifier**: A unique string key identifying a connected provider instance (e.g., "google", "microsoft")
- **Token_Store**: The SQLite-based persistence layer (cache.db tokens table) that stores OAuth credentials keyed by provider
- **Unified_Inbox**: A frontend view that aggregates email messages from all connected email providers into a single chronological list
- **Provider_View**: A frontend view that displays data from a single specific provider in isolation
- **Connection_Manager**: The backend subsystem responsible for managing OAuth flows, token lifecycle, and connection status for all providers simultaneously
- **Multi_Provider_Agent**: An agent that can operate across multiple connected providers to execute tasks spanning Gmail and Outlook or Drive and OneDrive
- **Credential_Resolver**: A dependency injection mechanism that resolves the correct OAuth credentials for a given provider when processing API requests

## Requirements

### Requirement 1: Simultaneous Provider Connections

**User Story:** As a user, I want to connect both Google and Microsoft accounts at the same time, so that I can manage all my email and files from a single workspace.

#### Acceptance Criteria

1. THE Account_Registry SHALL maintain independent connection states for each registered provider simultaneously
2. WHEN a user connects a Google account, THE Connection_Manager SHALL preserve any existing Microsoft connection, even if the new connection process fails partway through
3. WHEN a user connects a Microsoft account, THE Connection_Manager SHALL preserve any existing Google connection, even if the new connection process fails partway through
4. THE Token_Store SHALL store OAuth tokens independently per Provider_Identifier without overwriting tokens from other providers
5. WHEN a user disconnects one provider, THE Connection_Manager SHALL leave all other provider connections intact

### Requirement 2: Independent OAuth Token Management

**User Story:** As a user, I want each provider to have its own OAuth token lifecycle, so that refreshing or revoking one provider does not affect the other.

#### Acceptance Criteria

1. THE Token_Store SHALL persist one OAuth token record per Provider_Identifier with fields: access_token, refresh_token, token_uri, client_id, client_secret, scopes, and provider name
2. WHEN a token for one provider expires, THE Credential_Resolver SHALL refresh only that provider's token without affecting other providers
3. IF a token refresh fails for one provider, THEN THE Connection_Manager SHALL immediately mark only that provider as disconnected on the first failure and continue serving requests for other connected providers
4. THE Credential_Resolver SHALL resolve credentials by Provider_Identifier passed as a query parameter or path segment in API requests, including potentially expired tokens when refresh has failed

### Requirement 3: Provider-Scoped Email API Endpoints

**User Story:** As a user, I want to fetch emails from a specific provider or from all providers, so that I can view my inbox in the way that suits me best.

#### Acceptance Criteria

1. WHEN a request includes a provider query parameter, THE email endpoints SHALL return data only from the specified provider
2. WHEN a request omits the provider query parameter, THE email endpoints SHALL return aggregated data from all connected email providers
3. THE email endpoints SHALL include a "provider" field in each email response object identifying which provider the email originated from
4. IF the specified provider is not connected, THEN THE email endpoints SHALL return a 401 status with error code "PROVIDER_NOT_CONNECTED"
5. WHEN listing emails from multiple providers, THE email endpoints SHALL merge results sorted by date in descending order
6. WHEN aggregating emails from all providers and one provider is disconnected, THE email endpoints SHALL return a 401 status rather than partial results

### Requirement 4: Provider-Scoped Storage API Endpoints

**User Story:** As a user, I want to browse files from a specific cloud storage provider or see all files together, so that I can manage my documents across services.

#### Acceptance Criteria

1. WHEN a request includes a provider query parameter, THE storage endpoints SHALL return files only from the specified provider
2. WHEN a request omits the provider query parameter, THE storage endpoints SHALL return aggregated files from all connected storage providers
3. THE storage endpoints SHALL include a "provider" field in each file response object identifying which provider the file belongs to
4. IF the specified provider is not connected, THEN THE storage endpoints SHALL return a 401 status with error code "PROVIDER_NOT_CONNECTED"
5. WHEN performing write operations (move, rename, delete), THE storage endpoints SHALL require an explicit provider parameter to avoid ambiguity

### Requirement 5: Unified Dashboard Frontend

**User Story:** As a user, I want a dashboard that shows data from all my connected providers, so that I have a single place to manage my digital workspace.

#### Acceptance Criteria

1. THE frontend SHALL display a provider filter control allowing the user to select "All", "Google", or "Microsoft" as the active view
2. WHEN "All" is selected, THE frontend SHALL display aggregated data from all connected providers with visual indicators showing the source provider for each item
3. WHEN a specific provider is selected, THE frontend SHALL display data only from that provider
4. THE ConnectionsPanel SHALL show the connection status of each provider independently with the ability to connect or disconnect each one without affecting others
5. THE frontend SHALL display a visual badge or icon on each email and file item indicating its source provider
6. THE frontend SHALL default to "All" view showing aggregated data from all connected providers when no filter has been explicitly selected

### Requirement 6: Multi-Provider Agent Execution

**User Story:** As a user, I want the AI agents to work across all my connected providers, so that automation tasks span my entire workspace.

#### Acceptance Criteria

1. WHEN an agent task is executed without a provider parameter, THE Multi_Provider_Agent SHALL execute the task across all connected providers of the relevant type (email or storage)
2. WHEN an agent task includes a provider parameter, THE Multi_Provider_Agent SHALL execute the task only against the specified provider
3. THE Multi_Provider_Agent SHALL aggregate results from all providers into a single response when operating in multi-provider mode, including partial results when some providers fail
4. IF one provider fails during a multi-provider agent execution, THEN THE Multi_Provider_Agent SHALL complete the task for remaining providers and report partial results with the failure details
5. THE agent response SHALL include a "provider" field in each step result identifying which provider the action was performed on

### Requirement 7: Connection Status API

**User Story:** As a user, I want to see which providers are currently connected and healthy, so that I know which services are available.

#### Acceptance Criteria

1. THE /auth/status endpoint SHALL return the connection state of each provider independently with fields: connected (boolean), provider name, and last_verified timestamp
2. WHEN a provider token is valid, THE Connection_Manager SHALL report that provider as "connected"
3. WHEN a provider token is expired but refreshable, THE Connection_Manager SHALL attempt a refresh and report the result
4. IF a provider token is expired and not refreshable, THEN THE Connection_Manager SHALL report that provider as "disconnected" with a "requires_reauth" flag, ensuring the internal connection state matches the reported status
5. THE /connections endpoint SHALL support multiple providers being connected simultaneously and reflect the true state of each

### Requirement 8: Provider Data Isolation

**User Story:** As a user, I want each provider's data to remain logically separated in the cache, so that there is no data leakage between providers.

#### Acceptance Criteria

1. THE Token_Store SHALL use the Provider_Identifier as part of the primary key for all cached data
2. THE email cache SHALL namespace cache keys by Provider_Identifier to prevent cross-provider cache collisions
3. WHEN invalidating cache for one provider, THE cache layer SHALL leave other providers' cached data intact
4. THE classifications table SHALL associate each classification with its source Provider_Identifier
5. THE Token_Store SHALL enforce that each Provider_Identifier maps to exactly one set of credentials
