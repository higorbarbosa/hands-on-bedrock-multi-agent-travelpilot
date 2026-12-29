```mermaid
flowchart LR
 Client[CloudShell / Lambda Test] --> S[Supervisor Lambda]
 S <-->|Converse| N[Amazon Nova Lite]
 S --> F[Flight Lambda]
 S --> H[Hotel Lambda]
 S --> B[Budget Lambda]
 F -->|GetItem| D[(DynamoDB)]
 H -->|GetItem / confirmed PutItem| D
 S --> L[CloudWatch Logs]
```
