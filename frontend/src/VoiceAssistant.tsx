import { useEffect, useRef, useState } from 'react';
import { Mic, MicOff, Volume2, VolumeX, MessageSquare, X, Send } from 'lucide-react';

interface Props {
  presetName: string;
  data: any;
  onSwitchPreset: (name: string) => void;
  onSwitchTab: (tab: 'overview' | 'pilot' | 'capex' | 'scenarios') => void;
  onRunSimulation: () => void;
}

const QUICK_PROMPTS = [
  'What is my survival rate?',
  'How much extra cash do I need?',
  'What should I do first?',
  'Explain break-even and payback',
];

export default function VoiceAssistant({
  presetName,
  data,
  onSwitchPreset,
  onSwitchTab,
  onRunSimulation,
}: Props) {
  const [open, setOpen] = useState(false);
  const [listening, setListening] = useState(false);
  const [muted, setMuted] = useState(false);
  const [inputText, setInputText] = useState('');
  const [messages, setMessages] = useState<{ role: 'user' | 'assistant'; text: string }[]>([
    {
      role: 'assistant',
      text: 'Hi! Ask me about survival, extra cash, break-even, or say "Switch to Cafe" or "Open scenarios".',
    },
  ]);

  const recognitionRef = useRef<any>(null);

  const speak = (text: string) => {
    if (muted || typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.rate = 1.03;
    utter.pitch = 1.0;
    window.speechSynthesis.speak(utter);
  };

  const handleQuery = async (rawText: string) => {
    const text = rawText.trim();
    if (!text) return;

    setMessages((prev) => [...prev, { role: 'user', text }]);
    setInputText('');

    const lower = text.toLowerCase();

    if (lower.includes('switch to cafe') || lower.includes('select cafe')) {
      onSwitchPreset('Cafe');
      const reply = 'Switched to the Cafe preset and updated the 1,000 simulations.';
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      speak(reply);
      return;
    }
    if (lower.includes('switch to gym') || lower.includes('select gym')) {
      onSwitchPreset('Gym');
      const reply = 'Switched to the Gym preset and updated the 1,000 simulations.';
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      speak(reply);
      return;
    }
    if (lower.includes('switch to cloud kitchen') || lower.includes('select cloud kitchen')) {
      onSwitchPreset('Cloud Kitchen');
      const reply = 'Switched to the Cloud Kitchen preset and updated the 1,000 simulations.';
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      speak(reply);
      return;
    }
    if (lower.includes('open pilot') || lower.includes('open competition')) {
      onSwitchTab('pilot');
      const reply = 'Opened Pilot Evidence and Local Competition.';
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      speak(reply);
      return;
    }
    if (lower.includes('open capex') || lower.includes('open payback')) {
      onSwitchTab('capex');
      const reply = 'Opened CapEx and Payback milestones.';
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      speak(reply);
      return;
    }
    if (lower.includes('open scenario') || lower.includes('open lever')) {
      onSwitchTab('scenarios');
      const reply = 'Opened Scenarios and Strategic Action Levers.';
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      speak(reply);
      return;
    }
    if (lower.includes('run simulation') || lower.includes('re-run')) {
      onRunSimulation();
      const reply = 'Running 1,000 fresh Monte Carlo simulations now.';
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      speak(reply);
      return;
    }

    try {
      const res = await fetch('/api/advisor/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question: text,
          preset: presetName,
          kpis: data?.kpis ?? {},
          scenarios: data?.scenarios ?? [],
          actions: data?.actions ?? [],
          warnings: data?.warnings ?? [],
        }),
      });
      const json = await res.json();
      if (!res.ok) throw new Error('Advisor API request failed.');
      const reply = json.answer || 'I could not compute an answer for that.';
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      speak(reply);
    } catch {
      const reply = 'Could not reach the advisor backend on port 8000.';
      setMessages((prev) => [...prev, { role: 'assistant', text: reply }]);
      speak(reply);
    }
  };

  const toggleListening = () => {
    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

    if (!SpeechRec) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: 'Voice recognition is not supported in this browser. Use Chrome or Edge, or type below.',
        },
      ]);
      return;
    }

    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }

    const recognition = new SpeechRec();
    recognition.lang = 'en-IN';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => setListening(true);
    recognition.onend = () => setListening(false);
    recognition.onerror = () => {
      setListening(false);
      setMessages((prev) => [...prev, { role: 'assistant', text: 'Microphone input is unavailable. You can type your question.' }]);
    };
    recognition.onresult = (event: any) => {
      const transcript = event.results?.[0]?.[0]?.transcript;
      if (transcript) {
        handleQuery(transcript);
      }
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      setListening(false);
      setMessages((prev) => [...prev, { role: 'assistant', text: 'Could not start speech recognition. You can type your question.' }]);
    }
  };

  useEffect(() => {
    return () => {
      if (recognitionRef.current) recognitionRef.current.stop();
      if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    };
  }, []);

  return (
    <div className="fixed bottom-5 right-5 z-50">
      {!open ? (
        <button
          onClick={() => setOpen(true)}
          className="flex items-center gap-2 px-4 py-3 rounded-full bg-gradient-to-r from-emerald-500 to-teal-500 hover:brightness-110 text-slate-950 font-bold text-xs shadow-xl shadow-emerald-950/60 cursor-pointer transition"
        >
          <Mic className="w-4 h-4" /> Voice Advisor
        </button>
      ) : (
        <div className="w-88 bg-[#0F172A] border border-slate-700 rounded-2xl shadow-2xl flex flex-col overflow-hidden">
          <div className="flex items-center justify-between px-4 py-3 bg-slate-900 border-b border-slate-800">
            <div className="flex items-center gap-2 text-xs font-semibold text-emerald-400">
              <MessageSquare className="w-4 h-4" /> StartupStressTest Voice Advisor
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => {
                  if (!muted && 'speechSynthesis' in window) window.speechSynthesis.cancel();
                  setMuted(!muted);
                }}
                className="text-slate-400 hover:text-slate-200 cursor-pointer"
                title={muted ? 'Unmute voice' : 'Mute voice'}
              >
                {muted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
              </button>
              <button
                onClick={() => setOpen(false)}
                className="text-slate-400 hover:text-slate-200 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="p-3 space-y-2.5 max-h-64 overflow-y-auto text-xs">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`p-2.5 rounded-xl leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-emerald-600/20 border border-emerald-500/30 text-emerald-100 ml-6'
                    : 'bg-slate-950 border border-slate-800 text-slate-200 mr-4'
                }`}
              >
                {m.text}
              </div>
            ))}
          </div>

          <div className="px-3 pb-2 flex flex-wrap gap-1.5">
            {QUICK_PROMPTS.map((q) => (
              <button
                key={q}
                onClick={() => handleQuery(q)}
                className="text-[10px] px-2 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-300 cursor-pointer"
              >
                {q}
              </button>
            ))}
          </div>

          <div className="p-3 bg-slate-900 border-t border-slate-800 flex items-center gap-2">
            <button
              onClick={toggleListening}
              className={`p-2.5 rounded-xl transition cursor-pointer ${
                listening
                  ? 'bg-rose-600 text-white animate-pulse'
                  : 'bg-emerald-500 hover:bg-emerald-400 text-slate-950'
              }`}
              title={listening ? 'Stop listening' : 'Speak'}
            >
              {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
            </button>
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleQuery(inputText)}
              placeholder={listening ? 'Listening...' : 'Ask or say a command...'}
              className="flex-1 bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
            />
            <button
              onClick={() => handleQuery(inputText)}
              className="p-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 cursor-pointer"
            >
              <Send className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
