import React from 'react';
import { 
  X, 
  Layers, 
  Terminal, 
  ShieldCheck, 
  Cpu, 
  Zap, 
  Database, 
  FileCode2, 
  CheckCircle2,
  ArrowRight,
  ExternalLink
} from 'lucide-react';
import styles from './ArchitectureModal.module.css';

export default function ArchitectureModal({ isOpen, onClose, onLaunchWorkspace }) {
  if (!isOpen) return null;

  const architectureLayers = [
    {
      step: '01',
      title: 'Target System Under Test (SUT)',
      subtitle: 'External RAG Repository Intake',
      icon: FileCode2,
      color: '#60a5fa',
      points: [
        'User uploads complete external RAG zip archive (code, prompts, configs, venv specs).',
        'Static AST inspection auto-detects framework (FastAPI, Streamlit, LangChain, LlamaIndex).',
        'Main evaluator process NEVER imports arbitrary user code into the FastAPI kernel.',
      ],
    },
    {
      step: '02',
      title: 'Isolated Subprocess Manager',
      subtitle: 'Hermetic Sandbox Execution',
      icon: Terminal,
      color: '#818cf8',
      points: [
        'Dedicated virtual environment created via host Python 3.12 interpreter (sys.executable).',
        'Controlled execution with non-blocking subprocess streaming and health heartbeats.',
        'Standardized HTTP Post / Custom adapter mapping for uniform request & response parsing.',
      ],
    },
    {
      step: '03',
      title: 'Single-Query SUT Invariant',
      subtitle: 'Deterministic Query Routing',
      icon: Zap,
      color: '#fbbf24',
      points: [
        'Every question is executed against the target SUT exactly once per evaluation run.',
        'Exact generated answer, retrieved contexts, and network latency are captured synchronously.',
        'Identical output payload is dispatched concurrently to all configured metric judges.',
      ],
    },
    {
      step: '04',
      title: 'Dual Evaluation Engine',
      subtitle: 'RAGAS 0.4.3 & DeepEval 4.2.8 Synthesizer',
      icon: ShieldCheck,
      color: '#34d399',
      points: [
        'RAGAS: Faithfulness, Answer Relevancy, Context Precision, and Context Recall.',
        'DeepEval: G-Eval Groundedness, Hallucination Verification, and Answer Correctness.',
        'Diagnostic error resilience: missing prerequisites yield explicit reasons, NEVER zero.',
      ],
    },
  ];

  return (
    <div className={styles.overlay} onClick={onClose}>
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        <div className={styles.header}>
          <div className={styles.headerLeft}>
            <div className={styles.iconWrap}>
              <Layers size={18} />
            </div>
            <div>
              <h2 className={styles.title}>RAGLens Architecture Specification</h2>
              <p className={styles.subtitle}>
                Architectural design, execution boundary, and multi-evaluator pipeline
              </p>
            </div>
          </div>
          <button className={styles.closeBtn} onClick={onClose} aria-label="Close modal">
            <X size={18} />
          </button>
        </div>

        <div className={styles.body}>
          <div className={styles.flowDiagram}>
            <div className={styles.flowStep}>
              <span className={styles.stepTag}>INPUT</span>
              <span className={styles.stepName}>Uploaded RAG</span>
            </div>
            <ArrowRight size={14} className={styles.flowArrow} />
            <div className={styles.flowStep}>
              <span className={styles.stepTag}>SANDBOX</span>
              <span className={styles.stepName}>Subprocess Venv</span>
            </div>
            <ArrowRight size={14} className={styles.flowArrow} />
            <div className={styles.flowStep}>
              <span className={styles.stepTag}>ROUTER</span>
              <span className={styles.stepName}>Adapter API</span>
            </div>
            <ArrowRight size={14} className={styles.flowArrow} />
            <div className={styles.flowStep}>
              <span className={styles.stepTag}>JUDGES</span>
              <span className={styles.stepName}>RAGAS + DeepEval</span>
            </div>
            <ArrowRight size={14} className={styles.flowArrow} />
            <div className={styles.flowStep}>
              <span className={styles.stepTag}>INSIGHTS</span>
              <span className={styles.stepName}>Telemetry Report</span>
            </div>
          </div>

          <div className={styles.layersList}>
            {architectureLayers.map((layer) => {
              const Icon = layer.icon;
              return (
                <div key={layer.step} className={styles.layerCard}>
                  <div className={styles.layerHead}>
                    <div className={styles.stepBadge}>{layer.step}</div>
                    <div className={styles.layerIcon} style={{ color: layer.color }}>
                      <Icon size={16} />
                    </div>
                    <div>
                      <h3 className={styles.layerTitle}>{layer.title}</h3>
                      <span className={styles.layerSubtitle}>{layer.subtitle}</span>
                    </div>
                  </div>
                  <ul className={styles.pointsList}>
                    {layer.points.map((pt, i) => (
                      <li key={i} className={styles.pointItem}>
                        <CheckCircle2 size={13} className={styles.checkIcon} />
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        </div>

        <div className={styles.footer}>
          <button className={styles.cancelBtn} onClick={onClose}>
            Close
          </button>
          <button
            className={styles.primaryBtn}
            onClick={() => {
              onClose();
              if (onLaunchWorkspace) onLaunchWorkspace();
            }}
          >
            <span>Launch Evaluation Workspace</span>
            <ArrowRight size={15} />
          </button>
        </div>
      </div>
    </div>
  );
}
