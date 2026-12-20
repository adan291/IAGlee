# Implementation Plan: Multi-Account Providers

## Overview

Transform the AI Workspace Manager from a single-active-provider architecture into a true multi-account workspace where all registered providers can be connected simultaneously. The implementation follows a bottom-up approach: persistence layer first, then core services, API endpoints, agent integration, and finally frontend updates.

## Tasks

- [x] 1. Set up exceptions and data models
  - [x] 1.1 Create custom exceptions module
    - Create `app/providers/exceptions.py` with `ProviderNotConnectedError`, `TokenRefreshError`, and `ProviderRequiredError`
    - Each exception includes the relevant provider_id or operation name
    - _Requirements: 2.3, 2.4, 3.4, 4.4, 4.5_

  - [x] 1.2 Create response data models
    - Add `EmailResponse`, `FileResponse`, `ConnectionStatusResponse`, and `AgentStepResult` dataclasses to `app/schemas.py` or a new `app/models/responses.py`
    - Each response model includes a `provider` field for attribution
    - _Requirements: 3.3, 4.3, 6.5, 7.1_

- [x] 2. Implement Token Store migration and provider-keyed persistence
  - [x] 2.1 Create SQLite schema migration for tokens_v2
    - Add a `migrate_token_store()` function in `app/cache.py` that creates the `tokens_v2` table keyed by `provider_id`
    - Migrate existing data from `tokens` table (mapping `user_id='default'` to `provider_id='google'`)
    - Add `connected`, `last_verified`, and `provider_name` columns
    - Update `init_db()` to call migration on startup
    - _Requirements: 1.4, 2.1, 8.1, 8.5_

  - [x] 2.2 Update token CRUD functions for provider-keyed storage
    - Rewrite `save_token()`, `load_token()`, `delete_token()`, and `list_connected_providers()` to use `tokens_v2` table
    - Add `update_connection_state(provider_id, connected, last_verified)` function
    - Ensure each provider_id maps to exactly one credential set (UPSERT semantics)
    - _Requirements: 1.4, 2.1, 8.1, 8.5_

  - [ ]* 2.3 Write property test for token storage round-trip
    - **Property 2: Token Storage Round-Trip**
    - **Validates: Requirements 2.1, 1.4**

  - [ ]* 2.4 Write property test for token uniqueness per provider
    - **Property 14: Token Uniqueness Per Provider**
    - **Validates: Requirements 8.5**

- [x] 3. Implement provider-namespaced email cache and classifications
  - [x] 3.1 Update email cache to namespace keys by provider
    - Modify `cache_emails()` and `get_cached_emails()` to prefix cache keys with provider_id (format: `{provider_id}:emails:{query}:{max_results}:{page_token}`)
    - Add `invalidate_provider_email_cache(provider_id)` function that only clears one provider's cache
    - Keep `invalidate_email_cache()` for clearing all
    - _Requirements: 8.2, 8.3_

  - [x] 3.2 Add provider_id column to classifications table
    - Add migration to add `provider_id TEXT DEFAULT 'google'` column to `classifications` table
    - Create index `idx_classifications_provider` on `provider_id`
    - Update `save_classifications()` and `get_classifications()` to accept and filter by provider_id
    - _Requirements: 8.4_

  - [ ]* 3.3 Write property test for cache namespace isolation
    - **Property 13: Cache Namespace Isolation**
    - **Validates: Requirements 8.1, 8.2, 8.3**

  - [ ]* 3.4 Write property test for classification provider association
    - **Property 15: Classification Provider Association**
    - **Validates: Requirements 8.4**

- [x] 4. Checkpoint - Ensure all persistence tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Implement ConnectionManager
  - [x] 5.1 Create ConnectionManager class
    - Create `app/providers/connection_manager.py` with `ConnectionState` dataclass and `ConnectionManager` class
    - Implement `connect()`, `disconnect()`, `get_status()`, `get_all_statuses()`, and `mark_disconnected()` methods
    - `connect()` stores token data via the updated cache functions; uses try/except to ensure existing tokens are not modified on failure
    - `disconnect()` removes only the specified provider's token
    - _Requirements: 1.2, 1.3, 1.5, 7.1, 7.2, 7.4, 7.5_

  - [ ]* 5.2 Write property test for connection isolation
    - **Property 1: Connection Isolation**
    - **Validates: Requirements 1.2, 1.3, 1.5**

  - [ ]* 5.3 Write property test for connection status reflects true state
    - **Property 12: Connection Status Reflects True State**
    - **Validates: Requirements 7.1, 7.2, 7.5**

- [x] 6. Implement CredentialResolver
  - [x] 6.1 Create CredentialResolver class
    - Create `app/providers/credential_resolver.py` with `ResolvedCredentials` dataclass and `CredentialResolver` class
    - Implement `resolve(provider_id)` that loads token from store and returns `ResolvedCredentials`
    - Implement `resolve_all(provider_type)` that resolves credentials for all connected providers of a type; raises `ProviderNotConnectedError` if any registered provider is disconnected
    - Implement `refresh_if_expired(provider_id)` that attempts token refresh and marks disconnected on failure
    - _Requirements: 2.2, 2.3, 2.4, 3.4, 4.4_

  - [ ]* 6.2 Write property test for credential resolution correctness
    - **Property 4: Credential Resolution Correctness**
    - **Validates: Requirements 2.4, 3.4, 4.4**

  - [ ]* 6.3 Write property test for token refresh isolation
    - **Property 3: Token Refresh Isolation**
    - **Validates: Requirements 2.2, 2.3**

- [x] 7. Implement AccountRegistry (enhanced ProviderRegistry)
  - [x] 7.1 Evolve ProviderRegistry into AccountRegistry
    - Extend `app/providers/__init__.py` to add `AccountRegistry` class (or enhance existing `ProviderRegistry`)
    - Add `get_connected_email_providers()`, `get_connected_storage_providers()`, and `is_connected(provider_id)` methods
    - Integrate with `ConnectionManager` to check connection states
    - Maintain backward compatibility with existing `registry` global instance
    - _Requirements: 1.1, 1.4_

- [x] 8. Checkpoint - Ensure all core service tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 9. Implement MultiProviderEmailService
  - [x] 9.1 Create MultiProviderEmailService
    - Create `app/services/multi_email.py` with `MultiProviderEmailService` class
    - Implement `list_emails(provider, query, max_results, page_token)`: when provider is specified, fetch from that provider only; when None, aggregate from all connected email providers sorted by date descending
    - Implement `get_email(provider, msg_id)` requiring explicit provider
    - Use `CredentialResolver` for credential resolution
    - Return 401 with `PROVIDER_NOT_CONNECTED` if any provider is disconnected during aggregation
    - Include `provider` field in each email response object
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6_

  - [ ]* 9.2 Write property test for provider filter correctness (email)
    - **Property 5: Provider Filter Returns Only Specified Provider's Data**
    - **Validates: Requirements 3.1, 4.1**

  - [ ]* 9.3 Write property test for aggregated results contain all providers
    - **Property 6: Aggregated Results Contain All Providers**
    - **Validates: Requirements 3.2, 4.2**

  - [ ]* 9.4 Write property test for aggregated email sort order
    - **Property 7: Aggregated Email Sort Order**
    - **Validates: Requirements 3.5**

- [x] 10. Implement MultiProviderStorageService
  - [x] 10.1 Create MultiProviderStorageService
    - Create `app/services/multi_storage.py` with `MultiProviderStorageService` class
    - Implement `list_files(provider, query, max_results)`: when provider is specified, fetch from that provider only; when None, aggregate from all connected storage providers
    - Implement `move_file(provider, file_id, new_parent_id)` and `delete_file(provider, file_id)` requiring explicit provider parameter
    - Raise `ProviderRequiredError` for write operations without explicit provider
    - Include `provider` field in each file response object
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_

  - [ ]* 10.2 Write property test for write operations require explicit provider
    - **Property 9: Write Operations Require Explicit Provider**
    - **Validates: Requirements 4.5**

  - [ ]* 10.3 Write property test for provider attribution in responses
    - **Property 8: Provider Attribution in Responses**
    - **Validates: Requirements 3.3, 4.3, 6.5**

- [x] 11. Update API endpoints for multi-provider support
  - [x] 11.1 Update Gmail router with provider query parameter
    - Modify `app/routers/gmail.py` to accept optional `provider` query parameter on `/gmail/emails` and `/gmail/email/{msg_id}`
    - Wire endpoints to use `MultiProviderEmailService` instead of direct `gmail_service` calls
    - Return proper error responses (401 `PROVIDER_NOT_CONNECTED`, etc.)
    - Update cache key generation to include provider namespace
    - _Requirements: 3.1, 3.2, 3.4, 3.5, 3.6_

  - [x] 11.2 Update Drive router with provider query parameter
    - Modify `app/routers/drive.py` to accept optional `provider` query parameter on read endpoints (`/drive/files`)
    - Require explicit `provider` parameter on write endpoints (`/drive/move`, `/drive/rename`)
    - Wire endpoints to use `MultiProviderStorageService`
    - Return 400 `PROVIDER_REQUIRED` for write operations without provider
    - _Requirements: 4.1, 4.2, 4.4, 4.5_

  - [x] 11.3 Update Auth router for multi-provider connection status
    - Modify `app/routers/auth.py` `/auth/status` endpoint to use `ConnectionManager.get_all_statuses()`
    - Return per-provider status with fields: `connected`, `provider_name`, `last_verified`, `requires_reauth`
    - Ensure OAuth callbacks use `ConnectionManager.connect()` to preserve existing connections
    - Add `/auth/connections` endpoint that supports multiple simultaneous connections
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 1.2, 1.3_

- [x] 12. Checkpoint - Ensure all API endpoint tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 13. Implement MultiProviderAgent
  - [x] 13.1 Create MultiProviderAgent class
    - Create `app/agents/multi_provider_agent.py` inheriting from `BaseAgent`
    - Implement `execute(task, params)`: when params contains `provider`, execute only against that provider; otherwise execute across all connected providers of the relevant type
    - Wrap each provider's execution in try/except; capture failures with `success=False` and error detail
    - Include `provider` field in each step result
    - Aggregate results from all providers into a single `AgentResult`
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

  - [x] 13.2 Register MultiProviderAgent in agent router
    - Update `app/routers/agents.py` to register and expose the `multi_provider` agent
    - Add provider parameter support to agent execution endpoints
    - _Requirements: 6.1, 6.2_

  - [ ]* 13.3 Write property test for agent multi-provider execution with partial failure
    - **Property 10: Agent Multi-Provider Execution with Partial Failure**
    - **Validates: Requirements 6.1, 6.3, 6.4**

  - [ ]* 13.4 Write property test for agent provider-scoped execution
    - **Property 11: Agent Provider-Scoped Execution**
    - **Validates: Requirements 6.2**

- [x] 14. Implement frontend multi-provider support
  - [x] 14.1 Create provider filter control component
    - Create a `ProviderFilter` component in `frontend/src/components/` that renders "All", "Google", "Microsoft" filter options
    - Default selection is "All"
    - Store selected filter in Zustand store
    - Pass selected provider as query parameter to API calls
    - _Requirements: 5.1, 5.2, 5.3, 5.6_

  - [x] 14.2 Update ConnectionsPanel for independent provider management
    - Modify `frontend/src/components/ConnectionsPanel.tsx` to show each provider's connection status independently
    - Add connect/disconnect buttons per provider that don't affect other providers
    - Display `requires_reauth` state when applicable
    - _Requirements: 5.4, 7.1_

  - [x] 14.3 Add provider badges to email and file itemsMy Project 52438AA
    - Add visual badge/icon on each email and file item in `GmailPanel.tsx` and `DrivePanel.tsx` indicating source provider
    - Use distinct colors/icons for Google vs Microsoft
    - _Requirements: 5.5, 3.3, 4.3_

  - [x] 14.4 Wire frontend API calls with provider parameter
    - Update `frontend/src/api.ts` to pass `provider` query parameter based on filter selection
    - Handle new error codes (`PROVIDER_NOT_CONNECTED`, `PROVIDER_REQUIRED`) with appropriate user feedback via Toast
    - _Requirements: 5.1, 5.2, 5.3_

- [x] 15. Integration wiring and final validation
  - [x] 15.1 Wire dependency injection for new services
    - Update `app/deps.py` to expose `CredentialResolver`, `ConnectionManager`, and `AccountRegistry` as FastAPI dependencies
    - Replace `get_creds()` usage in updated routers with `CredentialResolver` dependency
    - Ensure backward compatibility for endpoints not yet migrated
    - _Requirements: 2.4, 1.1_

  - [ ]* 15.2 Write integration tests for multi-provider flows
    - Test full OAuth flow for Google + Microsoft simultaneous connection
    - Test end-to-end email aggregation with mocked provider adapters
    - Test agent execution across both providers with one failing mid-task
    - Test cache invalidation for one provider while other provider's cache remains warm
    - Test database migration from `tokens` to `tokens_v2` preserves existing data
    - _Requirements: 1.2, 1.3, 3.2, 3.6, 6.3, 8.3_

- [x] 16. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document
- Unit tests validate specific examples and edge cases
- The implementation uses Python (FastAPI backend) and TypeScript/React (frontend) matching the existing project stack
- Existing `ProviderRegistry` global instance must remain backward-compatible during migration
- The `get_creds()` dependency in `app/deps.py` should continue working for non-migrated endpoints

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["2.1", "3.1", "3.2"] },
    { "id": 2, "tasks": ["2.2", "2.3", "2.4", "3.3", "3.4"] },
    { "id": 3, "tasks": ["5.1", "6.1"] },
    { "id": 4, "tasks": ["5.2", "5.3", "6.2", "6.3", "7.1"] },
    { "id": 5, "tasks": ["9.1", "10.1"] },
    { "id": 6, "tasks": ["9.2", "9.3", "9.4", "10.2", "10.3"] },
    { "id": 7, "tasks": ["11.1", "11.2", "11.3"] },
    { "id": 8, "tasks": ["13.1"] },
    { "id": 9, "tasks": ["13.2", "13.3", "13.4"] },
    { "id": 10, "tasks": ["14.1", "14.2"] },
    { "id": 11, "tasks": ["14.3", "14.4"] },
    { "id": 12, "tasks": ["15.1"] },
    { "id": 13, "tasks": ["15.2"] }
  ]
}
```
