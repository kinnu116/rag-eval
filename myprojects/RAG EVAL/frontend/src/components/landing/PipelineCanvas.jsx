import React, { useEffect, useRef } from 'react';

/**
 * PipelineCanvas
 * High-performance HTML5 Canvas simulation for RAGLens opening experience.
 * Features:
 * - Living RAG pipeline network (Documents -> Chunking -> Embeddings -> Vector Store -> Retrieval -> Reranking -> LLM -> Evaluation)
 * - Directed packet flow along bezier data paths
 * - Magnetic cursor interaction & radial proximity glow
 * - Zero React re-renders during 60+ FPS animation loop
 * - Automatic high-DPI scaling & reduced-motion support
 */
export default function PipelineCanvas({ className, style }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animationFrameId;
    let isDestroyed = false;

    // Accessibility check
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // Mouse state tracked strictly in memory
    const mouse = {
      x: -1000,
      y: -1000,
      targetX: -1000,
      targetY: -1000,
      active: false,
      radius: 200,
    };

    // Canvas size
    let width = 0;
    let height = 0;
    let dpr = 1;

    // Pipeline Network Topology
    // Normalized coordinates (0..1) mapped to canvas width/height
    const rawNodes = [
      // Primary Data Pipeline (Top branch)
      { id: 'docs', label: 'DOCUMENTS', nx: 0.12, ny: 0.26, type: 'source', size: 5, alpha: 0.85 },
      { id: 'chunk', label: 'CHUNKING', nx: 0.24, ny: 0.22, type: 'process', size: 4.5, alpha: 0.75 },
      { id: 'embed', label: 'EMBEDDINGS', nx: 0.38, ny: 0.20, type: 'process', size: 5, alpha: 0.8 },
      { id: 'vdb', label: 'VECTOR STORE', nx: 0.52, ny: 0.22, type: 'storage', size: 6, alpha: 0.9 },
      { id: 'retrieval', label: 'RETRIEVAL', nx: 0.65, ny: 0.28, type: 'process', size: 5.5, alpha: 0.85 },
      { id: 'rerank', label: 'RERANKING', nx: 0.76, ny: 0.34, type: 'process', size: 4.5, alpha: 0.7 },
      { id: 'llm', label: 'LLM INFERENCE', nx: 0.86, ny: 0.44, type: 'model', size: 6, alpha: 0.9 },

      // Central / Evaluation Convergence (Bottom branch)
      { id: 'query', label: 'USER QUERY', nx: 0.16, ny: 0.62, type: 'input', size: 5, alpha: 0.8 },
      { id: 'q_embed', label: 'QUERY EMBED', nx: 0.32, ny: 0.58, type: 'process', size: 4.5, alpha: 0.7 },
      { id: 'q_retriever', label: 'SEMANTIC MATCH', nx: 0.48, ny: 0.54, type: 'process', size: 5.5, alpha: 0.85 },
      { id: 'ctx_assembly', label: 'CONTEXT PACK', nx: 0.62, ny: 0.60, type: 'process', size: 5, alpha: 0.8 },
      { id: 'eval', label: 'EVALUATION ENGINE', nx: 0.78, ny: 0.70, type: 'evaluator', size: 6.5, alpha: 0.95 },
      { id: 'ragas', label: 'RAGAS JUDGE', nx: 0.88, ny: 0.65, type: 'judge', size: 4, alpha: 0.65 },
      { id: 'deepeval', label: 'DEEPEVAL JUDGE', nx: 0.89, ny: 0.78, type: 'judge', size: 4, alpha: 0.65 },

      // Subtle Background Ambient Nodes (faded depth layers)
      { id: 'ast', label: 'AST ANALYZER', nx: 0.08, ny: 0.46, type: 'ambient', size: 3.5, alpha: 0.35 },
      { id: 'subproc', label: 'SUBPROCESS VENV', nx: 0.28, ny: 0.76, type: 'ambient', size: 3.5, alpha: 0.3 },
      { id: 'tok_cache', label: 'CACHE MATRIX', nx: 0.44, ny: 0.78, type: 'ambient', size: 3.5, alpha: 0.35 },
      { id: 'metrics_db', label: 'TELEMETRY BUS', nx: 0.66, ny: 0.82, type: 'ambient', size: 3.5, alpha: 0.3 },
    ];

    // Edges connecting pipeline nodes
    const rawEdges = [
      // Pipeline 1: Docs -> Chunks -> Embed -> VDB -> Retrieval -> Rerank -> LLM
      { from: 'docs', to: 'chunk' },
      { from: 'chunk', to: 'embed' },
      { from: 'embed', to: 'vdb' },
      { from: 'vdb', to: 'retrieval' },
      { from: 'retrieval', to: 'rerank' },
      { from: 'rerank', to: 'llm' },

      // Pipeline 2: Query -> Q_Embed -> Semantic Match -> Context -> LLM & Eval
      { from: 'query', to: 'q_embed' },
      { from: 'q_embed', to: 'q_retriever' },
      { from: 'q_retriever', to: 'ctx_assembly' },
      { from: 'vdb', to: 'q_retriever' }, // Cross connection: VDB feeds query retrieval
      { from: 'ctx_assembly', to: 'llm' }, // Context feeds LLM
      { from: 'ctx_assembly', to: 'eval' }, // Context feeds Evaluation
      { from: 'llm', to: 'eval' }, // Generated Answer feeds Evaluation

      // Pipeline 3: Eval -> Judges
      { from: 'eval', to: 'ragas' },
      { from: 'eval', to: 'deepeval' },

      // Cross-ambient telemetry links
      { from: 'ast', to: 'docs' },
      { from: 'subproc', to: 'q_embed' },
      { from: 'tok_cache', to: 'ctx_assembly' },
      { from: 'metrics_db', to: 'eval' },
    ];

    // Runtime node objects with magnetic displacement
    let nodes = [];
    let edges = [];
    let particles = [];
    let pulses = [];

    // Periodic pulsing nodes
    let lastPulseTime = 0;

    function initTopology() {
      nodes = rawNodes.map((n) => ({
        ...n,
        x: n.nx * width,
        y: n.ny * height,
        baseX: n.nx * width,
        baseY: n.ny * height,
        vx: 0,
        vy: 0,
        currentAlpha: n.alpha,
      }));

      const nodeMap = new Map();
      nodes.forEach((n) => nodeMap.set(n.id, n));

      edges = rawEdges
        .map((e) => {
          const fromNode = nodeMap.get(e.from);
          const toNode = nodeMap.get(e.to);
          if (!fromNode || !toNode) return null;
          return { fromNode, toNode };
        })
        .filter(Boolean);

      // Initialize Flowing Particles along edges
      const isMobile = width < 768;
      const particleCount = isMobile ? 32 : 72;
      particles = [];

      for (let i = 0; i < particleCount; i++) {
        const edge = edges[Math.floor(Math.random() * edges.length)];
        particles.push({
          edge,
          progress: Math.random(),
          speed: 0.0012 + Math.random() * 0.0028,
          size: 1.2 + Math.random() * 1.6,
          hue: Math.random() > 0.4 ? 'indigo' : 'cyan',
          alpha: 0.4 + Math.random() * 0.55,
        });
      }
    }

    function resize() {
      if (!canvas) return;
      const rect = canvas.getBoundingClientRect();
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = rect.width;
      height = rect.height;

      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      initTopology();
    }

    const resizeObserver = new ResizeObserver(() => resize());
    resizeObserver.observe(canvas);
    resize();

    // Mouse listener (bound on window to allow seamless pointer tracking)
    const handleMouseMove = (e) => {
      const rect = canvas.getBoundingClientRect();
      const x = e.clientX - rect.left;
      const y = e.clientY - rect.top;

      if (x >= -50 && x <= width + 50 && y >= -50 && y <= height + 50) {
        mouse.targetX = x;
        mouse.targetY = y;
        mouse.active = true;
      } else {
        mouse.active = false;
      }
    };

    const handleMouseLeave = () => {
      mouse.active = false;
    };

    window.addEventListener('mousemove', handleMouseMove, { passive: true });
    document.addEventListener('mouseleave', handleMouseLeave);

    // Main Simulation Loop
    let lastTime = performance.now();

    function render(currentTime) {
      if (isDestroyed) return;
      const dt = Math.min((currentTime - lastTime) / 1000, 0.1);
      lastTime = currentTime;

      // Smooth mouse coordinate lerping
      if (mouse.active) {
        mouse.x += (mouse.targetX - mouse.x) * 0.15;
        mouse.y += (mouse.targetY - mouse.y) * 0.15;
      } else {
        mouse.x += (-1000 - mouse.x) * 0.1;
        mouse.y += (-1000 - mouse.y) * 0.1;
      }

      // Clear with dark technical canvas backdrop
      ctx.clearRect(0, 0, width, height);

      // 1. Technical Grid & Crosshairs
      drawTechnicalGrid(ctx, width, height, mouse);

      // 2. Cursor Radial Illumination (Soft, professional spotlight)
      if (mouse.active && mouse.x > 0 && mouse.y > 0) {
        const glowGrad = ctx.createRadialGradient(mouse.x, mouse.y, 0, mouse.x, mouse.y, 220);
        glowGrad.addColorStop(0, 'rgba(99, 102, 241, 0.08)');
        glowGrad.addColorStop(0.4, 'rgba(59, 130, 246, 0.035)');
        glowGrad.addColorStop(1, 'rgba(0, 0, 0, 0)');
        ctx.fillStyle = glowGrad;
        ctx.beginPath();
        ctx.arc(mouse.x, mouse.y, 220, 0, Math.PI * 2);
        ctx.fill();
      }

      // 3. Node Physics & Magnetic Parallax
      if (!prefersReducedMotion) {
        nodes.forEach((node) => {
          let targetX = node.baseX;
          let targetY = node.baseY;

          if (mouse.active) {
            const dx = node.baseX - mouse.x;
            const dy = node.baseY - mouse.y;
            const dist = Math.hypot(dx, dy);

            // Subtle magnetic repulsion/drift field within 180px
            if (dist < 180 && dist > 1) {
              const force = (1 - dist / 180) * 16;
              const angle = Math.atan2(dy, dx);
              targetX += Math.cos(angle) * force;
              targetY += Math.sin(angle) * force;
            }
          }

          // Smooth spring damping back to target
          node.x += (targetX - node.x) * 0.1;
          node.y += (targetY - node.y) * 0.1;
        });
      }

      // 4. Draw Connecting Edges with Proximity Brightening
      edges.forEach((edge) => {
        const { fromNode, toNode } = edge;
        const midX = (fromNode.x + toNode.x) / 2;
        const midY = (fromNode.y + toNode.y) / 2;

        // Proximity to mouse
        let proximityAlpha = 0;
        if (mouse.active) {
          const dToMid = Math.hypot(midX - mouse.x, midY - mouse.y);
          if (dToMid < 180) {
            proximityAlpha = (1 - dToMid / 180) * 0.35;
          }
        }

        const baseAlpha = Math.min(fromNode.alpha, toNode.alpha) * 0.22;
        const totalAlpha = Math.min(baseAlpha + proximityAlpha, 0.65);

        ctx.beginPath();
        ctx.moveTo(fromNode.x, fromNode.y);

        // Smooth cubic/curved pipeline connection
        const dx = toNode.x - fromNode.x;
        const cp1x = fromNode.x + dx * 0.5;
        const cp1y = fromNode.y;
        const cp2x = fromNode.x + dx * 0.5;
        const cp2y = toNode.y;
        ctx.bezierCurveTo(cp1x, cp1y, cp2x, cp2y, toNode.x, toNode.y);

        ctx.strokeStyle = `rgba(99, 130, 246, ${totalAlpha})`;
        ctx.lineWidth = proximityAlpha > 0 ? 1.4 : 1.0;
        ctx.stroke();
      });

      // 5. Draw & Update Flowing Data Packets (Particles)
      if (!prefersReducedMotion) {
        particles.forEach((p) => {
          const { fromNode, toNode } = p.edge;
          p.progress += p.speed;

          if (p.progress >= 1) {
            p.progress = 0;
            // Optionally choose a new connected edge
            const possibleNext = edges.filter((e) => e.fromNode === toNode);
            if (possibleNext.length > 0 && Math.random() > 0.4) {
              p.edge = possibleNext[Math.floor(Math.random() * possibleNext.length)];
            }
          }

          // Evaluate cubic bezier point
          const t = p.progress;
          const dx = toNode.x - fromNode.x;
          const p0 = { x: fromNode.x, y: fromNode.y };
          const p1 = { x: fromNode.x + dx * 0.5, y: fromNode.y };
          const p2 = { x: fromNode.x + dx * 0.5, y: toNode.y };
          const p3 = { x: toNode.x, y: toNode.y };

          const x =
            Math.pow(1 - t, 3) * p0.x +
            3 * Math.pow(1 - t, 2) * t * p1.x +
            3 * (1 - t) * Math.pow(t, 2) * p2.x +
            Math.pow(t, 3) * p3.x;

          const y =
            Math.pow(1 - t, 3) * p0.y +
            3 * Math.pow(1 - t, 2) * t * p1.y +
            3 * (1 - t) * Math.pow(t, 2) * p2.y +
            Math.pow(t, 3) * p3.y;

          // Fade at edges of path
          const edgeFade = Math.sin(t * Math.PI);
          const packetAlpha = p.alpha * edgeFade;

          // Packet halo
          ctx.beginPath();
          ctx.arc(x, y, p.size, 0, Math.PI * 2);
          ctx.fillStyle =
            p.hue === 'cyan'
              ? `rgba(103, 232, 249, ${packetAlpha})`
              : `rgba(165, 180, 252, ${packetAlpha})`;
          ctx.fill();

          // Subtle outer packet glow
          if (p.size > 1.8 && packetAlpha > 0.3) {
            ctx.beginPath();
            ctx.arc(x, y, p.size * 2.2, 0, Math.PI * 2);
            ctx.fillStyle =
              p.hue === 'cyan'
                ? `rgba(56, 189, 248, ${packetAlpha * 0.25})`
                : `rgba(129, 140, 248, ${packetAlpha * 0.25})`;
            ctx.fill();
          }
        });
      }

      // 6. Occasional Soft Node Pulses
      if (!prefersReducedMotion && currentTime - lastPulseTime > 2600) {
        lastPulseTime = currentTime;
        const candidateNodes = nodes.filter((n) => n.type !== 'ambient');
        const pulsedNode = candidateNodes[Math.floor(Math.random() * candidateNodes.length)];
        if (pulsedNode) {
          pulses.push({
            x: pulsedNode.x,
            y: pulsedNode.y,
            radius: pulsedNode.size,
            maxRadius: pulsedNode.size * 4.5,
            alpha: 0.65,
          });
        }
      }

      // Render & update pulses
      for (let i = pulses.length - 1; i >= 0; i--) {
        const pulse = pulses[i];
        pulse.radius += dt * 32;
        pulse.alpha -= dt * 0.55;

        if (pulse.alpha <= 0 || pulse.radius >= pulse.maxRadius) {
          pulses.splice(i, 1);
          continue;
        }

        ctx.beginPath();
        ctx.arc(pulse.x, pulse.y, pulse.radius, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(129, 140, 248, ${pulse.alpha})`;
        ctx.lineWidth = 1;
        ctx.stroke();
      }

      // 7. Render Pipeline Nodes
      nodes.forEach((node) => {
        let nodeAlpha = node.alpha;
        let scale = 1;

        if (mouse.active) {
          const dist = Math.hypot(node.x - mouse.x, node.y - mouse.y);
          if (dist < 140) {
            const factor = 1 - dist / 140;
            nodeAlpha = Math.min(node.alpha + factor * 0.35, 1);
            scale = 1 + factor * 0.25;
          }
        }

        const radius = node.size * scale;

        // Subtle outer node halo
        ctx.beginPath();
        ctx.arc(node.x, node.y, radius * 2.4, 0, Math.PI * 2);
        ctx.fillStyle =
          node.type === 'evaluator'
            ? `rgba(16, 185, 129, ${nodeAlpha * 0.18})`
            : node.type === 'source' || node.type === 'input'
            ? `rgba(59, 130, 246, ${nodeAlpha * 0.16})`
            : `rgba(99, 102, 241, ${nodeAlpha * 0.15})`;
        ctx.fill();

        // Node center disc
        ctx.beginPath();
        ctx.arc(node.x, node.y, radius, 0, Math.PI * 2);
        ctx.fillStyle =
          node.type === 'evaluator'
            ? `rgba(52, 211, 153, ${nodeAlpha})`
            : node.type === 'model'
            ? `rgba(167, 139, 250, ${nodeAlpha})`
            : node.type === 'ambient'
            ? `rgba(148, 163, 184, ${nodeAlpha})`
            : `rgba(129, 140, 248, ${nodeAlpha})`;
        ctx.fill();

        // Node technical label (subtle uppercase monospace)
        if (node.type !== 'ambient' && width > 640) {
          ctx.font = '500 9px "JetBrains Mono", monospace';
          ctx.fillStyle = `rgba(148, 163, 184, ${nodeAlpha * 0.75})`;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'top';
          ctx.fillText(node.label, node.x, node.y + radius + 5);
        }
      });

      animationFrameId = requestAnimationFrame(render);
    }

    animationFrameId = requestAnimationFrame(render);

    return () => {
      isDestroyed = true;
      cancelAnimationFrame(animationFrameId);
      resizeObserver.disconnect();
      window.removeEventListener('mousemove', handleMouseMove);
      document.removeEventListener('mouseleave', handleMouseLeave);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      className={className}
      style={{
        display: 'block',
        width: '100%',
        height: '100%',
        pointerEvents: 'none',
        ...style,
      }}
      aria-hidden="true"
    />
  );
}

/**
 * Draws the technical grid, subtle coordinate ticks, and crosshairs
 */
function drawTechnicalGrid(ctx, width, height, mouse) {
  const gridSize = 56;
  const majorGrid = gridSize * 4;

  ctx.strokeStyle = 'rgba(255, 255, 255, 0.025)';
  ctx.lineWidth = 1;

  // Vertical grid lines
  for (let x = 0; x < width; x += gridSize) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, height);
    ctx.stroke();
  }

  // Horizontal grid lines
  for (let y = 0; y < height; y += gridSize) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(width, y);
    ctx.stroke();
  }

  // Major crosshairs at intersection vertices
  const crossSize = 3;
  ctx.strokeStyle = 'rgba(99, 102, 241, 0.12)';
  ctx.lineWidth = 1;

  for (let x = majorGrid; x < width; x += majorGrid) {
    for (let y = majorGrid; y < height; y += majorGrid) {
      ctx.beginPath();
      ctx.moveTo(x - crossSize, y);
      ctx.lineTo(x + crossSize, y);
      ctx.moveTo(x, y - crossSize);
      ctx.lineTo(x, y + crossSize);
      ctx.stroke();
    }
  }
}
