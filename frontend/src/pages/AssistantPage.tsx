import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Check,
  Copy,
  FileText,
  MessageSquarePlus,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { apiRequest, streamChatRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { ChatMessage, Citation, Conversation, DocumentItem } from '../types';
import { Badge, Button, Card, PageHeader } from '../components/ui/DesignSystem';

const SUGGESTED_QUESTIONS = [
  'What are the main methodologies used in these papers?',
  'Compare the datasets and evaluation metrics across all selected papers.',
  'Which paper reports the strongest experimental results, and what evidence supports that?',
  'What limitations appear repeatedly across these studies?',
  'Identify potential research opportunities based on these papers.',
  'Are there conflicting findings between these papers?',
];

export const AssistantPage: React.FC = () => {
  const { activeWorkspace, pushToast } = useAuth();
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [streamingText, setStreamingText] = useState('');
  const [streamingCitations, setStreamingCitations] = useState<Citation[]>([]);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState('');
  const bottomRef = useRef<HTMLDivElement>(null);

  const loadWorkspaceChatData = useCallback(async () => {
    if (!activeWorkspace) return;
    const [docList, convList] = await Promise.all([
      apiRequest<DocumentItem[]>(`/api/documents?workspace_id=${encodeURIComponent(activeWorkspace.id)}`),
      apiRequest<Conversation[]>(`/api/chat/history?workspace_id=${encodeURIComponent(activeWorkspace.id)}`),
    ]);
    const completed = docList.filter((d) => d.processing_status === 'completed');
    setDocs(completed);
    setConversations(convList);
    if (convList.length > 0) {
      setActiveConvId(convList[0].id);
      setMessages(convList[0].messages || []);
      setSelectedDocIds(convList[0].selected_document_ids || []);
    } else {
      setActiveConvId(null);
      setMessages([]);
      setSelectedDocIds([]);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    void loadWorkspaceChatData();
  }, [loadWorkspaceChatData]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingText]);

  const startNewThread = () => {
    setActiveConvId(null);
    setMessages([]);
    setStreamingText('');
    setStreamingCitations([]);
    setErrorBanner('');
  };

  const selectConversation = (conv: Conversation) => {
    setActiveConvId(conv.id);
    setMessages(conv.messages || []);
    setSelectedDocIds(conv.selected_document_ids || []);
    setErrorBanner('');
  };

  const deleteConversation = async (id: string) => {
    try {
      await apiRequest(`/api/chat/conversations/${id}`, { method: 'DELETE' });
      const remaining = conversations.filter((c) => c.id !== id);
      setConversations(remaining);
      if (activeConvId === id) {
        if (remaining[0]) selectConversation(remaining[0]);
        else startNewThread();
      }
    } catch (err) {
      pushToast(err instanceof Error ? err.message : 'Failed to delete conversation', 'error');
    }
  };

  const sendPrompt = async (promptText: string, regenerateMessageId?: string) => {
    if (!activeWorkspace || !promptText.trim() || streaming) return;
    const trimmed = promptText.trim();
    setErrorBanner('');

    let optimisticId: string | null = null;
    if (!regenerateMessageId) {
      optimisticId = `temp-u-${Date.now()}`;
      const optimisticUser: ChatMessage = {
        id: optimisticId,
        conversation_id: activeConvId || 'pending',
        role: 'user',
        content: trimmed,
        created_at: new Date().toISOString(),
        citations: [],
      };
      setMessages((prev) => [...prev, optimisticUser]);
      setInputText('');
    } else {
      setMessages((prev) => prev.filter((m) => m.id !== regenerateMessageId));
    }

    setStreaming(true);
    setStreamingText('');
    setStreamingCitations([]);

    let resolvedConvId = activeConvId;

    try {
      await streamChatRequest(
        {
          workspace_id: activeWorkspace.id,
          conversation_id: activeConvId,
          message: trimmed,
          selected_document_ids: selectedDocIds,
          regenerate_message_id: regenerateMessageId,
        },
        {
          onMeta: (meta) => {
            resolvedConvId = meta.conversation_id;
            setActiveConvId(meta.conversation_id);
            const cits = (meta.citations || []).map((c, idx) => ({
              id: `meta-cit-${idx}`,
              document_id: String(c.document_id || ''),
              document_title: String(c.document_title || ''),
              page_number: Number(c.page_number || 1),
              chunk_id: String(c.chunk_id || ''),
              excerpt: String(c.excerpt || ''),
              relevance_score: Number(c.relevance_score || 0),
            }));
            setStreamingCitations(cits);
          },
          onDelta: (delta) => {
            setStreamingText((prev) => prev + delta);
          },
          onDone: (done) => {
            const finalMsg = done.message as unknown as ChatMessage;
            setMessages((prev) => [...prev, finalMsg]);
            setStreamingText('');
            setStreamingCitations([]);
            setStreaming(false);
            if (resolvedConvId) {
              void apiRequest<Conversation[]>(
                `/api/chat/history?workspace_id=${encodeURIComponent(activeWorkspace.id)}`,
              ).then((list) => setConversations(list));
            }
          },
          onError: (detail) => {
            setErrorBanner(detail);
            setStreaming(false);
          },
        },
      );
    } catch (err) {
      if (optimisticId) {
        setMessages((prev) => prev.filter((m) => m.id !== optimisticId));
        setInputText(trimmed);
      }
      setErrorBanner(err instanceof Error ? err.message : 'Assistant request failed.');
    } finally {
      setStreaming(false);
    }
  };

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      window.setTimeout(() => setCopiedId(null), 1800);
    } catch {
      pushToast('Clipboard access denied.', 'error');
    }
  };

  const handleRegenerate = (assistantMsgIndex: number) => {
    const targetMsg = messages[assistantMsgIndex];
    const priorUser = [...messages.slice(0, assistantMsgIndex)]
      .reverse()
      .find((m) => m.role === 'user');
    if (priorUser && targetMsg) {
      void sendPrompt(priorUser.content, targetMsg.id);
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="RAG RESEARCH COPILOT"
        title="Contextual AI Research Assistant"
        subtitle="Interrogate individual papers, selected groups, or your entire collection with streaming RAG and page-level source citations."
        actions={
          <Button variant="secondary" size="sm" onClick={startNewThread}>
            <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
            New Thread
          </Button>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left Rail: Paper Scope & Conversation History */}
        <div className="lg:col-span-4 space-y-4">
          <Card className="bg-[#FAF8FF]">
            <div className="flex items-center justify-between mb-2">
              <h2 className="font-mono-tech text-[10px] font-semibold uppercase tracking-[0.14em] text-[#7047D7]">
                Retrieval Scope
              </h2>
              <button
                type="button"
                onClick={() => setSelectedDocIds([])}
                className="text-[11px] font-medium text-[#817B91] hover:text-[#7047D7]"
              >
                {selectedDocIds.length === 0 ? 'All Papers Active' : 'Reset to All'}
              </button>
            </div>
            <p className="text-[11px] text-[#817B91] mb-2.5">
              {selectedDocIds.length === 0
                ? `Searching across all ${docs.length} processed papers.`
                : `Restricted to ${selectedDocIds.length} selected paper(s).`}
            </p>
            <div className="space-y-1.5 max-h-44 overflow-y-auto pr-1">
              {docs.map((doc) => (
                <label
                  key={doc.id}
                  className={`flex items-start gap-2 rounded-xl border px-2.5 py-2 text-xs cursor-pointer transition-colors ${
                    selectedDocIds.includes(doc.id)
                      ? 'border-[#7047D7] bg-[#FFFFFF] shadow-xs'
                      : 'border-[#E9E2F3] bg-[#FFFFFF]/60 hover:bg-[#FFFFFF]'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={selectedDocIds.includes(doc.id)}
                    onChange={() =>
                      setSelectedDocIds((prev) =>
                        prev.includes(doc.id) ? prev.filter((x) => x !== doc.id) : [...prev, doc.id],
                      )
                    }
                    className="mt-0.5 accent-[#7047D7]"
                  />
                  <span className="truncate font-medium text-[#28243A]">
                    {doc.doc_metadata?.title || doc.filename}
                  </span>
                </label>
              ))}
            </div>
          </Card>

          <Card>
            <h2 className="font-mono-tech text-[10px] font-semibold uppercase tracking-[0.14em] text-[#817B91] mb-2.5">
              Conversation Threads
            </h2>
            {conversations.length === 0 ? (
              <p className="text-xs text-[#817B91]">No saved conversations yet.</p>
            ) : (
              <ul className="space-y-1.5 max-h-60 overflow-y-auto">
                {conversations.map((conv) => (
                  <li key={conv.id} className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => selectConversation(conv)}
                      className={`flex-1 truncate text-left rounded-xl px-2.5 py-2 text-xs border transition-colors ${
                        activeConvId === conv.id
                          ? 'bg-[#F4EEFF] border-[#7047D7] text-[#7047D7] font-semibold'
                          : 'border-transparent hover:bg-[#FAF8FF] text-[#28243A]'
                      }`}
                    >
                      {conv.title}
                    </button>
                    <button
                      type="button"
                      aria-label="Delete conversation"
                      onClick={() => void deleteConversation(conv.id)}
                      className="p-1.5 rounded-lg text-[#817B91] hover:text-[#B4236C] hover:bg-[#FFF0F7]"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        {/* Main Chat Surface */}
        <Card className="lg:col-span-8 flex flex-col p-0 overflow-hidden min-h-[600px] max-h-[75vh]">
          <div className="flex-1 overflow-y-auto p-5 space-y-5 bg-[#FFFFFF]">
            {messages.length === 0 && !streaming && (
              <div className="py-6 space-y-5">
                <div className="text-center max-w-lg mx-auto">
                  <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-[#F4EEFF] to-[#FFF0F7] border border-[#E9E2F3] text-[#7047D7]">
                    <Sparkles className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <h2 className="font-editorial mt-3 text-xl font-semibold text-[#28243A]">
                    Ask complex research questions across your literature
                  </h2>
                  <p className="mt-1 text-xs text-[#817B91]">
                    Responses are synthesized strictly from retrieved ChromaDB chunks with inline page references.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => void sendPrompt(q)}
                      className="text-left rounded-xl border border-[#E9E2F3] bg-[#FAF8FF] p-3 text-xs font-medium text-[#28243A] hover:border-[#7047D7] hover:bg-[#F4EEFF]/60 transition-colors"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((msg, idx) => (
              <div
                key={msg.id}
                className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
              >
                <div
                  className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                    msg.role === 'user'
                      ? 'bg-gradient-to-r from-[#7047D7] to-[#8C62E8] text-white shadow-xs'
                      : 'bg-[#FAF8FF] border border-[#E9E2F3] text-[#28243A]'
                  }`}
                >
                  {msg.content}
                </div>

                {msg.role === 'assistant' && (
                  <div className="mt-2 max-w-[88%] space-y-2">
                    <div className="flex items-center gap-2 text-[11px] text-[#817B91]">
                      <button
                        type="button"
                        onClick={() => void handleCopy(msg.id, msg.content)}
                        className="inline-flex items-center gap-1 rounded-md px-2 py-1 hover:bg-[#F4EEFF] hover:text-[#7047D7]"
                      >
                        {copiedId === msg.id ? (
                          <Check className="h-3 w-3" aria-hidden="true" />
                        ) : (
                          <Copy className="h-3 w-3" aria-hidden="true" />
                        )}
                        {copiedId === msg.id ? 'Copied' : 'Copy'}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleRegenerate(idx)}
                        disabled={streaming}
                        className="inline-flex items-center gap-1 rounded-md px-2 py-1 hover:bg-[#F4EEFF] hover:text-[#7047D7]"
                      >
                        <RefreshCw className="h-3 w-3" aria-hidden="true" />
                        Regenerate
                      </button>
                      {msg.model_used && <span className="font-mono-tech text-[10px]">{msg.model_used}</span>}
                    </div>

                    {msg.citations && msg.citations.length > 0 && (
                      <details className="rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] p-2.5 text-xs">
                        <summary className="cursor-pointer font-semibold text-[#7047D7]">
                          Source References ({msg.citations.length} retrieved evidence chunks)
                        </summary>
                        <div className="mt-2 space-y-2">
                          {msg.citations.map((cit, cIdx) => (
                            <div key={cit.id || cIdx} className="rounded-lg bg-[#FAF8FF] border border-[#E9E2F3] p-2.5">
                              <div className="flex items-center justify-between gap-2 font-semibold text-[#28243A]">
                                <span className="flex items-center gap-1.5 truncate">
                                  <FileText className="h-3.5 w-3.5 text-[#7047D7] shrink-0" aria-hidden="true" />
                                  {cit.document_title}
                                </span>
                                <Badge tone="purple">Page {cit.page_number}</Badge>
                              </div>
                              <p className="mt-1 text-[11px] text-[#817B91]">{cit.excerpt}</p>
                            </div>
                          ))}
                        </div>
                      </details>
                    )}
                  </div>
                )}
              </div>
            ))}

            {streaming && (
              <div className="flex flex-col items-start">
                <div className="max-w-[88%] rounded-2xl bg-[#FAF8FF] border border-[#E9E2F3] px-4 py-3 text-sm leading-relaxed text-[#28243A] whitespace-pre-wrap">
                  {streamingText || 'Retrieving relevant chunks and reasoning...'}
                  <span className="inline-block ml-1 h-3.5 w-1.5 bg-[#7047D7] animate-pulse align-middle" />
                </div>
                {streamingCitations.length > 0 && (
                  <p className="font-mono-tech mt-1.5 text-[10px] text-[#7047D7]">
                    Grounding response across {streamingCitations.length} evidence chunks...
                  </p>
                )}
              </div>
            )}

            {errorBanner && (
              <div
                role="alert"
                className="rounded-xl border border-[#E88ABF] bg-[#FFF0F7] px-4 py-3 text-xs font-medium text-[#B4236C]"
              >
                {errorBanner}
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void sendPrompt(inputText);
            }}
            className="border-t border-[#E9E2F3] bg-[#FAF8FF] p-3.5 flex items-end gap-2.5"
          >
            <label htmlFor="assistant-prompt-input" className="visually-hidden">
              Ask a research question
            </label>
            <textarea
              id="assistant-prompt-input"
              rows={2}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  void sendPrompt(inputText);
                }
              }}
              placeholder="Ask about methodologies, datasets, conflicting results, or research gaps..."
              className="flex-1 resize-none rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-3.5 py-2.5 text-sm text-[#28243A]"
            />
            <Button type="submit" loading={streaming} disabled={!inputText.trim()}>
              <Send className="h-4 w-4" aria-hidden="true" />
              Send
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
};
