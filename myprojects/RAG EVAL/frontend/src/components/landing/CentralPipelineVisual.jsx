import React, { useState } from 'react';
import { 
  Terminal, 
  FileText, 
  Search, 
  Layers, 
  Cpu, 
  FlaskConical, 
  ArrowRight,
  Sparkles,
  CheckCircle2
} from 'lucide-react';
import styles from './CentralPipelineVisual.module.css';

/**
 * CentralPipelineVisual
 * Interactive, high-fidelity central abstract RAG pipeline visualization.
 * Nodes: QUERY -> DOCUMENTS -> RETRIEVER -> CONTEXT -> LLM -> EVALUATION
 */
export default function CentralPipelineVisual({ onSelectNode }) {
  const [activeNode, setActiveNode] = useState(null);

  const pipelineNodes = [
    {
      id: 'query',
      label: 'QUERY',
      subtext: 'User prompt & intent',
      icon: Terminal,
      pill: 'k=1 Question',
      tagColor: '#60a5fa',
    },
    {
      id: 'docs',
      label: 'DOCUMENTS',
      subtext: 'Corpus & chunk index',
      icon: FileText,
      pill: 'Dense vectors',
      tagColor: '#818cf8',
    },
    {
      id: 'retriever',
      label: 'RETRIEVER',
      subtext: 'Semantic search & rank',
      icon: Search,
      pill: 'Top-5 chunks',
      tagColor: '#a78bfa',
    },
    {
      id: 'context',
      label: 'CONTEXT',
      subtext: 'Assembled evidence',
      icon: Layers,
      pill: 'Grounding text',
      tagColor: '#38bdf8',
    },
    {
      id: 'llm',
      label: 'LLM',
      subtext: 'Generator inference',
      icon: Cpu,
      pill: 'Synthesized reply',
      tagColor: '#c084fc',
    },
    {
      id: 'eval',
      label: 'EVALUATION',
      subtext: 'RAGAS & DeepEval',
      icon: FlaskConical,
      pill: 'Quality signals',
      tagColor: '#34d399',
    },
  ];

  return (
    <div className={styles.container}>
      <div className={styles.headerRow}>
        <div className={styles.titleBadge}>
          <span className={styles.indicatorDot} />
          <span className={styles.badgeText}>CORE PIPELINE OBSERVABILITY MATRIX</span>
        </div>
        <span className={styles.legendText}>
          Single-Query SUT Invariant • Zero Imported Code
        </span>
      </div>

      <div className={styles.nodesTrack}>
        {pipelineNodes.map((node, index) => {
          const Icon = node.icon;
          const isActive = activeNode === node.id;
          const isConnected = activeNode && (
            activeNode === node.id || 
            (index > 0 && pipelineNodes[index - 1].id === activeNode) ||
            (index < pipelineNodes.length - 1 && pipelineNodes[index + 1].id === activeNode)
          );

          return (
            <React.Fragment key={node.id}>
              <div
                className={`${styles.nodeCard} ${isActive ? styles.nodeCardActive : ''} ${
                  isConnected && !isActive ? styles.nodeCardConnected : ''
                }`}
                onMouseEnter={() => setActiveNode(node.id)}
                onMouseLeave={() => setActiveNode(null)}
                onClick={() => onSelectNode && onSelectNode(node.id)}
                role="button"
                tabIndex={0}
                style={{
                  '--accent-color': node.tagColor,
                }}
              >
                <div className={styles.iconCircle}>
                  <Icon size={16} />
                </div>
                <div className={styles.nodeBody}>
                  <div className={styles.nodeTop}>
                    <span className={styles.nodeLabel}>{node.label}</span>
                    <span className={styles.nodePill}>{node.pill}</span>
                  </div>
                  <span className={styles.nodeSubtext}>{node.subtext}</span>
                </div>
                {isActive && <div className={styles.hoverGlow} />}
              </div>

              {index < pipelineNodes.length - 1 && (
                <div className={`${styles.flowConnector} ${isConnected ? styles.flowActive : ''}`}>
                  <div className={styles.connectorLine}>
                    <div className={styles.pulseParticle} />
                  </div>
                  <ArrowRight size={13} className={styles.connectorArrow} />
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}
