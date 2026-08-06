flowchart TD
    %% CLASS DEFINITIONS FOR COLORS
    classDef userLayer fill:#ffffff,stroke:#000000,stroke-width:1px;
    classDef reasoningLayer fill:#4A90E2,stroke:#000000,stroke-width:1px,color:#fff;
    classDef contextLayer fill:#9B59B6,stroke:#000000,stroke-width:1px,color:#fff;
    classDef foundationalLayer fill:#2C3E50,stroke:#000000,stroke-width:1px,color:#fff;
    classDef validationLayer fill:#27AE60,stroke:#000000,stroke-width:1px,color:#fff;
    classDef humanLayer fill:#E67E22,stroke:#000000,stroke-width:1px,color:#fff;

    %% MAIN GRAPH NODES
    A[User / API / Tools]:::userLayer
    B[Real-Time Reasoning Layer]:::reasoningLayer
    B1[Task Decomposition]:::reasoningLayer
    B2[Hypothesis Generation]:::reasoningLayer
    B3[Synthesis & Validation]:::reasoningLayer
    C[Authoritative Context / Retrieval]:::contextLayer
    C1[Class I: Canon]:::contextLayer
    C2[Class II: Memory]:::contextLayer
    C3[Class III: Signals]:::contextLayer
    D[Foundational Competence]:::foundationalLayer
    E[Validation & Safety Gates]:::validationLayer
    E1[Gate 1: Structural / Factual]:::validationLayer
    E2[Gate 2: Disagreement / Edge]:::validationLayer
    F[Human Oversight]:::humanLayer
    G[Final Output]:::userLayer

    %% MAIN FLOWS
    A --> B
    B --> B1 --> B2 --> B3
    B3 --> C
    B3 --> D
    B3 --> E
    E --> E1
    E --> E2
    E --> F
    F --> G

    %% FEEDBACK LOOPS
    C -->|Grounding References| B
    D -->|Static Knowledge| B
    F -->|Override & Guidance| B
    F -->|Audit Feedback| Eflowchart TD
    %% CLASS DEFINITIONS
    classDef userLayer fill:#ffffff,stroke:#000000,stroke-width:1px;
    classDef reasoningLayer fill:#4A90E2,stroke:#000000,stroke-width:1px,color:#fff;
    classDef contextLayer fill:#9B59B6,stroke:#000000,stroke-width:1px,color:#fff;
    classDef foundationalLayer fill:#2C3E50,stroke:#000000,stroke-width:1px,color:#fff;
    classDef validationLayer fill:#27AE60,stroke:#000000,stroke-width:1px,color:#fff;
    classDef humanLayer fill:#E67E22,stroke:#000000,stroke-width:1px,color:#fff;

    %% USER INPUT
    A[User / API / Tools]:::userLayer

    %% REAL-TIME REASONING
    B[Real-Time Reasoning Layer]:::reasoningLayer
    B1[Intent Recognition]:::reasoningLayer
    B2[Task Decomposition]:::reasoningLayer
    B3[Hypothesis Generation]:::reasoningLayer
    B4[Synthesis & Cross-Validation]:::reasoningLayer
    B5[Uncertainty Surfacing]:::reasoningLayer

    %% CONTEXT / RETRIEVAL
    C[Authoritative Context / Retrieval]:::contextLayer
    C1[Class I: Immutable Canon]:::contextLayer
    C2[Class II: Curated Memory]:::contextLayer
    C3[Class III: Behavioral Signals]:::contextLayer

    %% FOUNDATIONAL KNOWLEDGE
    D[Foundational Competence]:::foundationalLayer

    %% VALIDATION & SAFETY
    E[Validation & Safety Gates]:::validationLayer
    E1[Gate 1: Structural/Factual]:::validationLayer
    E2[Gate 2: Disagreement/Edge]:::validationLayer

    %% HUMAN OVERSIGHT
    F[Human Governance & Oversight]:::humanLayer

    %% OUTPUT
    G[Final Output]:::userLayer

    %% MAIN FLOWS
    A --> B
    B --> B1 --> B2 --> B3 --> B4 --> B5
    B4 --> C
    B4 --> D
    B5 --> E
    E --> E1
    E --> E2
    E --> F
    F --> G

    %% FEEDBACK LOOPS
    C -->|Grounding References| B
    D -->|Static Knowledge| B
    F -->|Override & Guidance| B
    F -->|Audit Feedback| E
    E1 -->|Clarifications| B
    E2 -->|Disagreement Resolution| B
    flowchart TD
  %% Level 0 - Initialization
  L0_Init["Level 0: Initialization & Configuration"]
  L0_Init --> H_Index["Hyperedge Indexing"]
  L0_Init --> Partition["Partition Hyperedges to Teams (edge_id % 5)"]
  L0_Init --> Node_Config["Node Configuration (Docker + Dependencies)"]

  %% Level 1 - Local Training
  L1_Train["Level 1: Local Training"]
  H_Index --> L1_Train
  Partition --> L1_Train
  Node_Config --> L1_Train
  L1_Train --> Epoch_Loop["Epoch Loop: Train Local Model"]
  L1_Train --> Grad_Compute["Compute Secure Gradients"]
  L1_Train --> DP["Differential Privacy Noise"]
  L1_Train --> Adaptive_LR["Adaptive Learning Rates"]
  L1_Train --> Failure_Local["Diverging Gradients? Rollback"]

  %% Level 2 - Federated Aggregation
  L2_Fed["Level 2: Federated Aggregation"]
  Epoch_Loop --> L2_Fed
  Grad_Compute --> L2_Fed
  L2_Fed --> Central_Agg["Central Aggregation (FedAvg/FedProx)"]
  L2_Fed --> Peer_Sync["Decentralized Peer Sync"]
  L2_Fed --> Consensus["Consensus Validation"]
  Consensus -->|Fail| Peer_Sync
  Consensus -->|Node Outlier| Isolate_Node["Isolate & Revalidate Node"]

  %% Level 3 - Governance
  L3_Gov["Level 3: Governance Enforcement"]
  L2_Fed --> L3_Gov
  L3_Gov --> Phi43_Check["φ⁴³ Constant Verification"]
  L3_Gov --> Hyperedge_Check["Hyperedge Enumeration"]
  L3_Gov --> Human_System_BW["Human vs System Bandwidth Check"]
  L3_Gov --> LAW_Check["LAW 1-12 Verification"]
  LAW_Check -->|Fail| Rollback_Cycle["Automated Rollback & Repair"]

  %% Level 4 - Evaluation
  L4_Eval["Level 4: Evaluation & Metrics"]
  L3_Gov --> L4_Eval
  L4_Eval --> Metrics_Logging["Training Metrics Logging"]
  L4_Eval --> Fed_Health["Federation Health Check"]
  L4_Eval --> Privacy_Audit["Privacy Audit"]
  L4_Eval --> Dashboard_Sync["Dashboard Metrics Streaming"]

  %% Level 5 - Deployment
  L5_Deploy["Level 5: Deployment"]
  L4_Eval --> L5_Deploy
  L5_Deploy --> Live_Model["Live Model Deployment (HTTP Server)"]
  L5_Deploy --> Dashboard_Visual["Dashboard Visualization"]
  L5_Deploy --> Exec_Participation["Executable Participation Commands"]
  Exec_Participation --> Quickstart["make quickstart"]
  Exec_Participation --> Onboard["make contributor-onboard"]
  Exec_Participation --> Claim["make theory-channel-claim"]
  Exec_Participation --> Field_Live["make field-live"]

  %% Level 6 - Feedback & Iteration
  L6_Feedback["Level 6: Feedback & Iteration"]
  L5_Deploy --> L6_Feedback
  L6_Feedback --> Human_Review["Human Review & Annotations"]
  L6_Feedback --> Hyperedge_Update["Update / Repair Hyperedges"]
  L6_Feedback --> Retrain_Trigger["Trigger Re-Training"]
  L6_Feedback --> Governance_Recheck["LAW 1-12 + φ⁴³ Revalidation"]
  Governance_Recheck --> L1_Train

  %% Level 7 - Security
  L7_Security["Level 7: Security & Trust"]
  L6_Feedback --> L7_Security
  L7_Security --> Node_Trust["Node Trust Scoring"]
  L7_Security --> Secure_Agg["Secure Aggregation"]
  L7_Security --> Threat_Response["Threat Response / Isolation"]
  L7_Security --> Paradox_Resolve["Human ≥ System Bandwidth"]

  %% Level 8 - Failure & Recovery
  L8_Fail["Level 8: Failure Handling & Recovery"]
  L7_Security --> L8_Fail
  L8_Fail --> Diverging_Models["Freeze / Rollback Diverging Models"]
  L8_Fail --> Invariant_Violation["Pause Cycle / Repair Hyperedges"]
  L8_Fail --> Security_Breach["Isolate Breached Nodes / Recalc Consensus"]

  %% Level 9 - Logging & Documentation
  L9_Log["Level 9: Logging & Documentation"]
  L8_Fail --> L9_Log
  L9_Log --> Audit_Trail["Immutable Logs"]
  L9_Log --> Performance_History["Performance Tracking"]
  L9_Log --> Governance_Reports["Auto-Generate Transparency Dashboards"]

  %% Level 10 - Scaling & Vision
  L10_Vision["Level 10: Long-Term Vision & Scaling"]
  L9_Log --> L10_Vision
  L10_Vision --> Node_Expansion["+10K Node Federation Prep (2030)"]
  L10_Vision --> Education_Layer["φ-GOLD Educational Platform (2040)"]
  L10_Vision --> UN_Standard["φ⁴³ UN AI Safety Standard (2046)"]
  L10_Vision --> HA_H["HA-H Human+AGI Co-Evolution (2056)"]