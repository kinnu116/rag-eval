import React from 'react';
import { 
  FileText, 
  Scissors, 
  Binary, 
  Database, 
  Search, 
  Layers, 
  Bot, 
  MessageSquare,
  ArrowRight 
} from 'lucide-react';
import styles from './ArchitectureDiagram.module.css';

export default function ArchitectureDiagram({ analysis }) {
  if (!analysis) return null;

  const nodes = [
    {
      id: 'docs',
      label: 'Documents',
      icon: FileText,
      value: analysis.report_json?.files_inspected ? `${analysis.report_json.files_inspected} files` : 'Project Files',
      detected: true
    },
    {
      id: 'chunking',
      label: 'Chunking',
      icon: Scissors,
      value: analysis.chunking_strategy,
      detected: analysis.chunking_strategy && analysis.chunking_strategy !== 'not detected'
    },
    {
      id: 'embeddings',
      label: 'Embeddings',
      icon: Binary,
      value: analysis.embedding_model,
      detected: analysis.embedding_model && analysis.embedding_model !== 'not detected'
    },
    {
      id: 'vector_store',
      label: 'Vector Store',
      icon: Database,
      value: analysis.vector_db,
      detected: analysis.vector_db && analysis.vector_db !== 'not detected'
    },
    {
      id: 'retriever',
      label: 'Retriever',
      icon: Search,
      value: analysis.vector_db !== 'not detected' ? `${analysis.vector_db} query` : 'not detected',
      detected: analysis.vector_db && analysis.vector_db !== 'not detected'
    },
    {
      id: 'reranker',
      label: 'Reranker',
      icon: Layers,
      value: analysis.reranker,
      detected: analysis.reranker && analysis.reranker !== 'not detected'
    },
    {
      id: 'llm',
      label: 'LLM',
      icon: Bot,
      value: analysis.llm_provider,
      detected: analysis.llm_provider && analysis.llm_provider !== 'not detected'
    },
    {
      id: 'answer',
      label: 'Answer',
      icon: MessageSquare,
      value: analysis.framework !== 'unknown' ? `${analysis.framework} API` : 'Evaluation Output',
      detected: analysis.framework && analysis.framework !== 'unknown'
    }
  ];

  return (
    <div className={styles.diagramContainer}>
      <div className={styles.flowHeader}>
        <span className={styles.title}>Pipeline Architecture Flow</span>
        <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
          Documents → Chunking → Embeddings → Vector Store → Retriever → Reranker → LLM → Answer
        </span>
      </div>

      <div className={styles.flowRow}>
        {nodes.map((node, index) => {
          const Icon = node.icon;
          const isDetected = node.detected;

          return (
            <React.Fragment key={node.id}>
              <div className={`${styles.node} ${isDetected ? styles.detectedNode : styles.undetectedNode}`}>
                <div className={styles.nodeHeader}>
                  <Icon size={14} />
                  <span>{node.label}</span>
                </div>
                <div className={isDetected ? styles.nodeValue : styles.undetectedValue} title={node.value}>
                  {node.value || 'not detected'}
                </div>
              </div>

              {index < nodes.length - 1 && (
                <div className={styles.arrow}>
                  <ArrowRight size={16} />
                </div>
              )}
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}
