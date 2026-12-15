import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Maximize2, Network, Search, Sparkles, ZoomIn, ZoomOut } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { KnowledgeEntity, KnowledgeGraphData } from '../types';
import { Badge, Button, Card, EmptyState, PageHeader } from '../components/ui/DesignSystem';

const TYPE_COLORS: Record<
  string,
  { fill: string; stroke: string; badge: 'purple' | 'pink' | 'neutral' | 'success' | 'danger' }
> = {
  paper: { fill: '#7047D7', stroke: '#5E38C2', badge: 'purple' },
  author: { fill: '#8C62E8', stroke: '#7047D7', badge: 'purple' },
  algorithm: { fill: '#E88ABF', stroke: '#C2649D', badge: 'pink' },
  dataset: { fill: '#4F7CAC', stroke: '#3A5F87', badge: 'neutral' },
  methodology: { fill: '#7047D7', stroke: '#8C62E8', badge: 'purple' },
  topic: { fill: '#9A82D9', stroke: '#7047D7', badge: 'neutral' },
  finding: { fill: '#2D8A68', stroke: '#1E664B', badge: 'success' },
  limitation: { fill: '#D14B8F', stroke: '#B4236C', badge: 'pink' },
};

export const KnowledgeGraphPage: React.FC = () => {
  const { activeWorkspace, pushToast } = useAuth();
  const [graph, setGraph] = useState<KnowledgeGraphData | null>(null);
  const [typeFilter, setTypeFilter] = useState<string>('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedEntity, setSelectedEntity] = useState<KnowledgeEntity | null>(null);
  const [extracting, setExtracting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  // Interactive graph state: zoom, pan, and draggable node offsets
  const [zoom, setZoom] = useState(1);
  const [nodeOverrides, setNodeOverrides] = useState<Record<string, { x: number; y: number }>>({});
  const draggingIdRef = useRef<string | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  const loadGraph = useCallback(async () => {
    if (!activeWorkspace) return;
    try {
      const data = await apiRequest<KnowledgeGraphData>(
        `/api/knowledge-graph?workspace_id=${encodeURIComponent(activeWorkspace.id)}`,
      );
      setGraph(data);
      setNodeOverrides({});
      if (data.entities.length > 0) {
        setSelectedEntity((curr) => curr || data.entities[0]);
      }
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to load knowledge graph', 'error');
    }
  }, [activeWorkspace, pushToast]);

  useEffect(() => {
    void loadGraph();
  }, [loadGraph]);

  const handleExtract = async () => {
    if (!activeWorkspace) return;
    setExtracting(true);
    setErrorMsg('');
    try {
      const res = await apiRequest<{ entities_extracted: number; relationships_extracted: number }>(
        '/api/knowledge-graph/extract',
        {
          method: 'POST',
          body: JSON.stringify({ workspace_id: activeWorkspace.id }),
        },
      );
      pushToast(
        `Extracted ${res.entities_extracted} entities & ${res.relationships_extracted} relationships.`,
        'success',
      );
      await loadGraph();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Knowledge extraction failed';
      setErrorMsg(msg);
      pushToast(msg, 'error');
    } finally {
      setExtracting(false);
    }
  };

  const visibleEntities = useMemo(() => {
    if (!graph) return [];
    return graph.entities.filter((e) => {
      const matchesType = typeFilter === 'all' || e.entity_type === typeFilter;
      const matchesQuery =
        !searchTerm.trim() || e.name.toLowerCase().includes(searchTerm.toLowerCase());
      return matchesType && matchesQuery;
    });
  }, [graph, typeFilter, searchTerm]);

  const basePositions = useMemo(() => {
    const width = 820;
    const height = 500;
    const cx = width / 2;
    const cy = height / 2;
    const papers = visibleEntities.filter((e) => e.entity_type === 'paper');
    const others = visibleEntities.filter((e) => e.entity_type !== 'paper');

    const positions = new Map<string, { x: number; y: number }>();
    papers.forEach((p, idx) => {
      const angle = (2 * Math.PI * idx) / Math.max(1, papers.length);
      const r = papers.length === 1 ? 0 : 95;
      positions.set(p.id, { x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle) });
    });
    others.forEach((o, idx) => {
      const angle = (2 * Math.PI * idx) / Math.max(1, others.length);
      const r = 195 + (idx % 2) * 38;
      positions.set(o.id, { x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle) });
    });
    return { width, height, positions };
  }, [visibleEntities]);

  const getNodePos = (id: string) => nodeOverrides[id] || basePositions.positions.get(id);

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const dragId = draggingIdRef.current;
    if (!dragId || !svgRef.current) return;
    const rect = svgRef.current.getBoundingClientRect();
    const viewW = basePositions.width / zoom;
    const viewH = basePositions.height / zoom;
    const viewX = (basePositions.width - viewW) / 2;
    const viewY = (basePositions.height - viewH) / 2;
    const x = viewX + ((e.clientX - rect.left) / rect.width) * viewW;
    const y = viewY + ((e.clientY - rect.top) / rect.height) * viewH;
    setNodeOverrides((prev) => ({ ...prev, [dragId]: { x, y } }));
  };

  const visibleIdSet = new Set(visibleEntities.map((e) => e.id));
  const visibleEdges = (graph?.relationships || []).filter(
    (r) => visibleIdSet.has(r.source_entity_id) && visibleIdSet.has(r.target_entity_id),
  );

  const entityById = useMemo(() => {
    const map = new Map<string, KnowledgeEntity>();
    (graph?.entities || []).forEach((e) => map.set(e.id, e));
    return map;
  }, [graph]);

  const selectedRelationships = useMemo(() => {
    if (!selectedEntity || !graph) return [];
    return graph.relationships.filter(
      (r) => r.source_entity_id === selectedEntity.id || r.target_entity_id === selectedEntity.id,
    );
  }, [selectedEntity, graph]);

  const entityTypes = Array.from(new Set((graph?.entities || []).map((e) => e.entity_type)));
  const viewW = basePositions.width / zoom;
  const viewH = basePositions.height / zoom;
  const viewX = (basePositions.width - viewW) / 2;
  const viewY = (basePositions.height - viewH) / 2;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="CONCEPTUAL TOPOLOGY"
        title="Research Knowledge Graph"
        subtitle="Drag nodes, filter entity classes, and click any node to inspect relationships and page-grounded evidence."
        actions={
          <Button onClick={() => void handleExtract()} loading={extracting}>
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            Extract / Refresh Graph
          </Button>
        }
      />

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-[#E88ABF] bg-[#FFF0F7] px-4 py-3 text-xs font-medium text-[#B4236C]">
          {errorMsg}
        </div>
      )}

      {!graph || graph.entities.length === 0 ? (
        <EmptyState
          icon={<Network className="h-6 w-6" />}
          title="No knowledge graph entities extracted yet"
          description="Process papers and click 'Extract / Refresh Graph' (or run Research Analysis) to populate factual entities and relationships."
          action={
            <Button onClick={() => void handleExtract()} loading={extracting}>
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              Extract Knowledge Graph
            </Button>
          }
        />
      ) : (
        <>
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setTypeFilter('all')}
                className={`rounded-xl border px-3 py-1.5 text-xs font-semibold ${
                  typeFilter === 'all'
                    ? 'border-[#7047D7] bg-[#F4EEFF] text-[#7047D7]'
                    : 'border-[#E9E2F3] bg-[#FFFFFF] text-[#817B91]'
                }`}
              >
                All ({graph.entities.length})
              </button>
              {entityTypes.map((et) => (
                <button
                  key={et}
                  type="button"
                  onClick={() => setTypeFilter(et)}
                  className={`rounded-xl border px-3 py-1.5 text-xs font-semibold capitalize ${
                    typeFilter === et
                      ? 'border-[#7047D7] bg-[#F4EEFF] text-[#7047D7]'
                      : 'border-[#E9E2F3] bg-[#FFFFFF] text-[#817B91]'
                  }`}
                >
                  {et} ({graph.entities.filter((e) => e.entity_type === et).length})
                </button>
              ))}
            </div>

            <div className="relative w-full md:w-64">
              <Search className="h-3.5 w-3.5 text-[#817B91] absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
              <label htmlFor="kg-search" className="visually-hidden">Search graph entities</label>
              <input
                id="kg-search"
                type="search"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search entities..."
                className="w-full rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] pl-8 pr-3 py-1.5 text-xs text-[#28243A]"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* Interactive Draggable & Zoomable Graph Canvas */}
            <Card className="lg:col-span-8 bg-[#FAF8FF] p-3 relative">
              <div className="absolute right-5 top-5 z-10 flex items-center gap-1 rounded-xl border border-[#E9E2F3] bg-[#FFFFFF]/90 p-1 shadow-xs">
                <button
                  type="button"
                  aria-label="Zoom in"
                  onClick={() => setZoom((z) => Math.min(2, Number((z + 0.2).toFixed(1))))}
                  className="rounded-lg p-1.5 text-[#28243A] hover:bg-[#F4EEFF]"
                >
                  <ZoomIn className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  aria-label="Zoom out"
                  onClick={() => setZoom((z) => Math.max(0.6, Number((z - 0.2).toFixed(1))))}
                  className="rounded-lg p-1.5 text-[#28243A] hover:bg-[#F4EEFF]"
                >
                  <ZoomOut className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  aria-label="Reset graph layout"
                  onClick={() => {
                    setZoom(1);
                    setNodeOverrides({});
                  }}
                  className="rounded-lg p-1.5 text-[#28243A] hover:bg-[#F4EEFF]"
                >
                  <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>

              <svg
                ref={svgRef}
                role="img"
                aria-label="Interactive Research Knowledge Graph"
                viewBox={`${viewX} ${viewY} ${viewW} ${viewH}`}
                onPointerMove={handlePointerMove}
                onPointerUp={() => {
                  draggingIdRef.current = null;
                }}
                onPointerLeave={() => {
                  draggingIdRef.current = null;
                }}
                className="w-full h-[500px] rounded-xl bg-[#FFFFFF] border border-[#E9E2F3] pw-dot-grid select-none"
              >
                {visibleEdges.map((edge) => {
                  const s = getNodePos(edge.source_entity_id);
                  const t = getNodePos(edge.target_entity_id);
                  if (!s || !t) return null;
                  const isHighlighted =
                    selectedEntity &&
                    (edge.source_entity_id === selectedEntity.id ||
                      edge.target_entity_id === selectedEntity.id);
                  const midX = (s.x + t.x) / 2;
                  const midY = (s.y + t.y) / 2;
                  return (
                    <g key={edge.id}>
                      <line
                        x1={s.x}
                        y1={s.y}
                        x2={t.x}
                        y2={t.y}
                        stroke={isHighlighted ? '#7047D7' : '#DFD6EE'}
                        strokeWidth={isHighlighted ? 2.2 : 1.2}
                      />
                      {isHighlighted && (
                        <text
                          x={midX}
                          y={midY - 4}
                          textAnchor="middle"
                          fontSize="8.5"
                          fontWeight="600"
                          fill="#7047D7"
                        >
                          {edge.relationship_type}
                        </text>
                      )}
                    </g>
                  );
                })}

                {visibleEntities.map((ent) => {
                  const pos = getNodePos(ent.id);
                  if (!pos) return null;
                  const style = TYPE_COLORS[ent.entity_type] || TYPE_COLORS.topic;
                  const isSelected = selectedEntity?.id === ent.id;
                  const radius = ent.entity_type === 'paper' ? 17 : 12;
                  const shortLabel = ent.name.length > 20 ? `${ent.name.slice(0, 18)}…` : ent.name;

                  return (
                    <g
                      key={ent.id}
                      onPointerDown={() => {
                        draggingIdRef.current = ent.id;
                        setSelectedEntity(ent);
                      }}
                      className="cursor-grab active:cursor-grabbing"
                    >
                      {isSelected && (
                        <circle
                          cx={pos.x}
                          cy={pos.y}
                          r={radius + 6}
                          fill="#F4EEFF"
                          stroke="#8C62E8"
                          strokeDasharray="3 2"
                          strokeWidth={1.2}
                        />
                      )}
                      <circle
                        cx={pos.x}
                        cy={pos.y}
                        r={isSelected ? radius + 2 : radius}
                        fill={style.fill}
                        stroke={isSelected ? '#28243A' : style.stroke}
                        strokeWidth={isSelected ? 2 : 1.5}
                      />
                      <text
                        x={pos.x}
                        y={pos.y + radius + 14}
                        textAnchor="middle"
                        fontSize="10"
                        fontWeight={isSelected ? '700' : '500'}
                        fill="#28243A"
                      >
                        {shortLabel}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </Card>

            {/* Evidence Inspector */}
            <Card className="lg:col-span-4 space-y-4">
              <h2 className="text-sm font-semibold text-[#28243A] border-b border-[#E9E2F3] pb-2">
                Node Evidence Inspector
              </h2>
              {selectedEntity ? (
                <div className="space-y-3 text-xs">
                  <div>
                    <Badge tone={TYPE_COLORS[selectedEntity.entity_type]?.badge || 'purple'}>
                      {selectedEntity.entity_type}
                    </Badge>
                    <h3 className="font-editorial mt-2 text-lg font-semibold text-[#28243A]">
                      {selectedEntity.name}
                    </h3>
                    {selectedEntity.description && (
                      <p className="mt-1 text-[#817B91] leading-relaxed">{selectedEntity.description}</p>
                    )}
                  </div>

                  <div>
                    <h4 className="font-semibold text-[#28243A] mb-1.5">
                      Connected Relationships ({selectedRelationships.length})
                    </h4>
                    <ul className="space-y-1.5 max-h-48 overflow-y-auto">
                      {selectedRelationships.map((rel) => {
                        const src = entityById.get(rel.source_entity_id);
                        const tgt = entityById.get(rel.target_entity_id);
                        return (
                          <li key={rel.id} className="rounded-lg border border-[#E9E2F3] bg-[#FAF8FF] p-2">
                            <span className="font-semibold text-[#7047D7]">{src?.name}</span>{' '}
                            <span className="font-mono-tech text-[10px] text-[#817B91]">→ {rel.relationship_type} →</span>{' '}
                            <span className="font-semibold text-[#28243A]">{tgt?.name}</span>
                            {rel.evidence_quote && (
                              <p className="mt-1 italic text-[#817B91]">
                                &ldquo;{rel.evidence_quote}&rdquo;
                                {rel.page_number ? ` (p. ${rel.page_number})` : ''}
                              </p>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  </div>

                  {selectedEntity.evidence.length > 0 && (
                    <div>
                      <h4 className="font-semibold text-[#28243A] mb-1.5">Paper Evidence</h4>
                      <ul className="space-y-1.5 max-h-36 overflow-y-auto">
                        {selectedEntity.evidence.map((ev, i) => (
                          <li key={i} className="rounded-lg border border-[#E9E2F3] p-2">
                            <p className="font-medium text-[#28243A]">
                              {ev.paper_title || 'Source Paper'}
                              {ev.page_number ? ` · Page ${ev.page_number}` : ''}
                            </p>
                            {ev.quote && <p className="italic text-[#817B91] mt-0.5">&ldquo;{ev.quote}&rdquo;</p>}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-xs text-[#817B91]">Click any node in the graph to inspect its evidence.</p>
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
