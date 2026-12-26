# P8.4 Dependency DAG

```mermaid
flowchart TD
    P840["P8.4.0 Architecture Freeze"]
    P841["P8.4.1 Permission FSM & UX"]
    P842["P8.4.2 CameraX Lifecycle"]
    P843["P8.4.3 GS1 DataMatrix Parser"]
    P844["P8.4.4 Security & Unit Tests"]
    P845["P8.4.5 RMX3998 Device Test"]
    P846["P8.4.6 Final Certification"]

    P840 --> P841
    P841 --> P842
    P842 --> P843
    P843 --> P844
    P844 --> P845
    P845 --> P846
```
