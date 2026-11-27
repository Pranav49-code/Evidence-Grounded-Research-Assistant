import type { ResearchConversation } from "@/types";

export const SUGGESTED_RESEARCH_QUESTIONS: string[] = [
  "What methods are commonly used for fake news detection?",
  "Compare transformer-based and traditional machine learning approaches.",
  "What evaluation metrics are used in research papers?",
  "What limitations do researchers identify in existing approaches?",
];

/**
 * Static UI preview fixtures for Phase 10.6.
 * Aligned with FastAPI AskResponse schema; clearly labelled as demo data
 * and not connected to live RAG/verification endpoints.
 */
export const DEMO_CONVERSATIONS: ResearchConversation[] = [
  {
    id: "demo-verified",
    title: "Verified answer with citations (Demo)",
    isDemo: true,
    messages: [
      {
        id: "demo-v-1",
        role: "user",
        content:
          "Compare transformer-based and traditional machine learning approaches.",
        messageStatus: "demo",
        isDemo: true,
      },
      {
        id: "demo-v-2",
        role: "assistant",
        content:
          "Static UI preview of a **VERIFIED** response:\n\n- **Feature representation**: Traditional ML models (such as SVM or Logistic Regression with TF-IDF) rely on engineered lexical features, whereas transformer models learn contextual token representations.\n- **Data & compute trade-offs**: Traditional methods train quickly on smaller datasets, while transformers typically achieve higher accuracy when fine-tuned on domain corpora.",
        generatedAnswer:
          "Traditional ML models such as SVM and Logistic Regression with TF-IDF rely on engineered lexical features, whereas transformer models learn contextual representations. Traditional methods train quickly on smaller datasets, while transformers typically achieve higher accuracy when fine-tuned on domain corpora.",
        messageStatus: "demo",
        answerStatus: "VERIFIED",
        abstention: {
          abstain: false,
          reason: "All generated claims are supported by the retrieved evidence.",
        },
        retrievedEvidence: [
          {
            chunk_id: "sample-chunk-01",
            source: "sample-ml-comparison.pdf",
            page_number: 4,
            rerank_score: 0.912,
            text: "Classical classifiers such as Support Vector Machines and Logistic Regression paired with TF-IDF features remain competitive baselines on small datasets and require minimal compute, but depend heavily on surface lexical cues.",
          },
          {
            chunk_id: "sample-chunk-02",
            source: "sample-transformer-survey.pdf",
            page_number: 9,
            rerank_score: 0.884,
            text: "Pre-trained transformer architectures capture bidirectional contextual semantics across sentences and consistently outperform bag-of-words baselines when fine-tuned on sufficient domain-labelled examples, at the cost of higher GPU memory and training time.",
          },
        ],
        citations: [
          {
            chunk_id: "sample-chunk-01",
            source: "sample-ml-comparison.pdf",
            page_number: 4,
          },
          {
            chunk_id: "sample-chunk-02",
            source: "sample-transformer-survey.pdf",
            page_number: 9,
          },
        ],
        claims: [
          "Traditional ML models with TF-IDF rely on surface lexical features and require minimal compute.",
          "Fine-tuned transformer models capture contextual representations and outperform bag-of-words baselines on sufficient domain data.",
        ],
        verificationResults: [
          {
            claim:
              "Traditional ML models with TF-IDF rely on surface lexical features and require minimal compute.",
            verdict: "SUPPORTED",
            explanation:
              "Sample verification note: Chunk sample-chunk-01 directly states that SVM and Logistic Regression with TF-IDF require minimal compute and depend on surface lexical cues.",
            evidence: [
              {
                chunk_id: "sample-chunk-01",
                source: "sample-ml-comparison.pdf",
                page_number: 4,
              },
            ],
          },
          {
            claim:
              "Fine-tuned transformer models capture contextual representations and outperform bag-of-words baselines on sufficient domain data.",
            verdict: "SUPPORTED",
            explanation:
              "Sample verification note: Chunk sample-chunk-02 states that pre-trained transformers capture bidirectional contextual semantics and outperform bag-of-words baselines when fine-tuned on sufficient domain examples.",
            evidence: [
              {
                chunk_id: "sample-chunk-02",
                source: "sample-transformer-survey.pdf",
                page_number: 9,
              },
            ],
          },
        ],
        isDemo: true,
      },
    ],
  },
  {
    id: "demo-abstained",
    title: "Abstained answer & verdicts (Demo)",
    isDemo: true,
    messages: [
      {
        id: "demo-a-1",
        role: "user",
        content:
          "What accuracy did the 2026 benchmark report for zero-shot detection?",
        messageStatus: "demo",
        isDemo: true,
      },
      {
        id: "demo-a-2",
        role: "assistant",
        content:
          "I cannot present this answer as fully evidence-verified.\n\nReason: 1 claim(s) lack sufficient supporting evidence.",
        generatedAnswer:
          "The 2026 benchmark reported 94% accuracy for zero-shot detection across all evaluated domains, while supervised baselines achieved 88%.",
        messageStatus: "demo",
        answerStatus: "ABSTAINED",
        abstention: {
          abstain: true,
          reason: "1 claim(s) lack sufficient supporting evidence.",
        },
        retrievedEvidence: [
          {
            chunk_id: "sample-chunk-03",
            source: "sample-evaluation-study.pdf",
            page_number: 11,
            rerank_score: 0.641,
            text: "In our 2024 evaluation split, supervised RoBERTa baselines reached 88.2% macro-F1 on in-domain articles. Zero-shot transfer results for future 2026 benchmarks were not measured in this study.",
          },
        ],
        citations: [
          {
            chunk_id: "sample-chunk-03",
            source: "sample-evaluation-study.pdf",
            page_number: 11,
          },
        ],
        claims: [
          "The 2026 benchmark reported 94% accuracy for zero-shot detection.",
          "Supervised baselines achieved 88% in the 2024 evaluation split.",
        ],
        verificationResults: [
          {
            claim:
              "The 2026 benchmark reported 94% accuracy for zero-shot detection.",
            verdict: "NOT_ENOUGH_EVIDENCE",
            explanation:
              "Retrieved passage sample-chunk-03 explicitly notes that 2026 benchmark results were not measured in the study.",
            evidence: [],
          },
          {
            claim:
              "Supervised baselines achieved 88% in the 2024 evaluation split.",
            verdict: "SUPPORTED",
            explanation:
              "Chunk sample-chunk-03 reports supervised RoBERTa baselines reaching 88.2% macro-F1.",
            evidence: [
              {
                chunk_id: "sample-chunk-03",
                source: "sample-evaluation-study.pdf",
                page_number: 11,
              },
            ],
          },
        ],
        isDemo: true,
      },
    ],
  },
  {
    id: "demo-empty-states",
    title: "Empty evidence & missing metadata (Demo)",
    isDemo: true,
    messages: [
      {
        id: "demo-e-1",
        role: "user",
        content: "Example with no retrieved evidence or citations.",
        messageStatus: "demo",
        isDemo: true,
      },
      {
        id: "demo-e-2",
        role: "assistant",
        content:
          "I cannot present this answer as fully evidence-verified.\n\nReason: No relevant research evidence was retrieved.",
        messageStatus: "demo",
        answerStatus: "ABSTAINED",
        abstention: {
          abstain: true,
          reason: "No relevant research evidence was retrieved.",
        },
        retrievedEvidence: [],
        citations: [],
        claims: [],
        verificationResults: [],
        isDemo: true,
      },
    ],
  },
];
