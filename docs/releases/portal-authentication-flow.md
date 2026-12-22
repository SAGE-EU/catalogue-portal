# Portal authentication flow status

## Existing flows

Participant Discovery is served by the backend iSHARE client. It reads a selected connector's signed capabilities, follows its associated Identity Provider, and builds an iSHARE authorization request. The existing `/connectors/login` and `/connectors/return` endpoints implement the MVP connector login. `/connectors/return` exchanges the authorization code using a client assertion, then currently decodes the ID Token payload without verifying its signature. Consequently this callback must not be treated as cryptographically verified identity.

The existing OIDC `/request` and `/checkin` endpoints are a separate Portal login configured for the EOSC AAI integration. They do not implement the SAGE participant-selected iSHARE flow.

## Protocol implementation available for reuse

`IShareParticipantRegistryClient.build_authorization_request_jwt` creates a signed then encrypted Request Object with a 30 second lifetime and an `x5c` signing chain. `exchange_authorization_code` creates a separate `private_key_jwt` client assertion. Connector and IdP capabilities discovery already resolve associated IdP and service endpoints. These are reusable protocol primitives, but the currently configured login is a connector login and its callback is not a validated Portal session flow.

## Blockers to secure Portal login

The repository's staging and production environment examples contain placeholders for the Portal Party ID, private-key path, and full certificate-chain path. No configured key/certificate material or deployment credentials were available in this checkout. Without those, a valid Portal identity cannot sign requests or client assertions. IdP encryption certificates are read from Participant Registry party records; their availability is dependent on real registered records.

The configured routes do not implement OIDC discovery against the selected IdP, ID Token signature/issuer/audience/expiry validation, or UserInfo `sub` matching. The current callback only decodes the JWT payload and checks nonce. Do not rely on its claims for authorization or claim verified identity. A production Portal login needs usable IdP discovery metadata (`issuer`, `jwks_uri`, `userinfo_endpoint`), reachable endpoints and representative responses, plus the registered Portal signing identity. No real IdP authorization flow could be run without these deployment inputs.

## Sessions and logout

Existing application sessions use a signed cookie identifier and a server-side in-memory backend. The connector callback creates a fresh session. Logout deletes the local session and cookie. It does not terminate the IdP SSO session. The in-memory backend is process-local and is not shared across replicas. The SAGE flow must not assume refresh tokens; iSHARE H2M disallows them.

## Dashboard handoff

Participant Discovery's existing connector selection preserves direct navigation to the connector dashboard. No documented Dashboard-side endpoint or one-time handoff-code contract is present in this repository. Therefore the Connector Keycloak access token is not passed to the Dashboard. Do not put it in a URL or browser storage. Dashboard token handoff requires a documented server-to-server exchange contract supported by the Dashboard.

## Deferred and out of scope

- Secure participant-selected Portal login callback and session establishment, pending the configured Portal signing identity and validated IdP metadata/response contract.
- ID Token and UserInfo validation, pending discovery metadata and an implementable validated flow.
- IdP logout, pending its advertised logout contract.
- Dashboard token handoff, pending a Dashboard-supported exchange contract.
- Restricted Assets Flow is out of scope.

The existing MVP direct-to-Dashboard option remains independent. Automated verification should use `SAGE_PORTAL_ENVIRONMENT=production` when checking production connector filtering. Mocked tests do not establish real IdP or Dashboard interoperability.
