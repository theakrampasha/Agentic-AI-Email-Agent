import React, { createContext, useCallback, useContext, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  EyeOff,
  Info,
  Loader2,
  Lock,
  Send,
  ShieldAlert,
  X,
  XCircle,
} from 'lucide-react';

const UIContext = createContext(null);

function getVariantStyles(isDark) {
  return {
    success: {
      iconBg: isDark
        ? 'bg-emerald-400/15 text-emerald-300 border border-emerald-400/35 shadow-[0_0_20px_rgba(16,185,129,0.2)]'
        : 'bg-emerald-50 text-emerald-600 border border-emerald-200',
      btn: 'bg-gradient-to-r from-[#10B981] to-[#059669] hover:brightness-110 text-white font-semibold shadow-[0_6px_18px_rgba(16,185,129,0.28)]',
      Icon: CheckCircle2,
    },
    info: {
      iconBg: isDark
        ? 'bg-cyan-400/15 text-cyan-300 border border-cyan-400/35 shadow-[0_0_20px_rgba(34,211,238,0.2)]'
        : 'bg-violet-50 text-[#5B21B6] border border-violet-200',
      btn: isDark
        ? 'bg-gradient-to-r from-[#22D3EE] to-[#A78BFA] hover:brightness-105 text-slate-950 font-semibold shadow-[0_0_20px_rgba(34,211,238,0.3)]'
        : 'bg-gradient-to-r from-[#5B21B6] to-[#8B5CF6] hover:brightness-110 text-white font-semibold shadow-[0_6px_18px_rgba(91,33,182,0.3)]',
      Icon: Info,
    },
    confirm: {
      iconBg: isDark
        ? 'bg-cyan-400/15 text-cyan-300 border border-cyan-400/35 shadow-[0_0_20px_rgba(34,211,238,0.2)]'
        : 'bg-violet-50 text-[#5B21B6] border border-violet-200',
      btn: isDark
        ? 'bg-gradient-to-r from-[#22D3EE] to-[#A78BFA] hover:brightness-105 text-slate-950 font-semibold shadow-[0_0_20px_rgba(34,211,238,0.3)]'
        : 'bg-gradient-to-r from-[#5B21B6] to-[#8B5CF6] hover:brightness-110 text-white font-semibold shadow-[0_6px_18px_rgba(91,33,182,0.3)]',
      Icon: Send,
    },
    warning: {
      iconBg: isDark
        ? 'bg-amber-400/15 text-amber-300 border border-amber-400/35 shadow-[0_0_20px_rgba(245,158,11,0.2)]'
        : 'bg-violet-50 text-[#6D28D9] border border-violet-200',
      btn: isDark
        ? 'bg-gradient-to-r from-[#22D3EE] to-[#A78BFA] hover:brightness-105 text-slate-950 font-semibold shadow-[0_0_20px_rgba(34,211,238,0.3)]'
        : 'bg-gradient-to-r from-[#5B21B6] to-[#8B5CF6] hover:brightness-110 text-white font-semibold shadow-[0_6px_18px_rgba(91,33,182,0.3)]',
      Icon: AlertTriangle,
    },
    danger: {
      iconBg: isDark
        ? 'bg-rose-500/15 text-rose-300 border border-rose-400/35 shadow-[0_0_20px_rgba(244,63,94,0.2)]'
        : 'bg-rose-50 text-rose-600 border border-rose-200',
      btn: isDark
        ? 'bg-gradient-to-r from-[#F43F5E] to-[#EC4899] hover:brightness-110 text-white font-semibold shadow-[0_6px_18px_rgba(244,63,94,0.3)]'
        : 'bg-gradient-to-r from-[#4C1D95] to-[#7C3AED] hover:brightness-110 text-white font-semibold shadow-[0_6px_18px_rgba(91,33,182,0.3)]',
      Icon: ShieldAlert,
    },
  };
}

export function sanitizeUiError(raw) {
  if (!raw) return 'An unexpected error occurred. Please try again.';
  const str = String(raw);
  if (str.includes('Traceback') || str.length > 260) {
    return 'The operation could not be completed. Please verify your settings and try again.';
  }
  return str;
}

export function UIProvider({ children, theme = 'dark' }) {
  const isDark = theme !== 'light';
  const [modal, setModal] = useState(null);
  const [busy, setBusy] = useState(false);
  const [passwordInput, setPasswordInput] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [toasts, setToasts] = useState([]);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const toast = useCallback(
    ({ type = 'success', title, message, duration = 5000 }) => {
      const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { id, type, title, message }]);
      if (duration > 0) {
        setTimeout(() => dismissToast(id), duration);
      }
    },
    [dismissToast]
  );

  const closeModal = useCallback(() => {
    if (busy) return;
    if (modal?.resolve) modal.resolve(false);
    setModal(null);
    setPasswordInput('');
    setShowPw(false);
  }, [busy, modal]);

  const confirm = useCallback((options) => {
    return new Promise((resolve) => {
      setModal({ type: 'confirm', ...options, resolve });
    });
  }, []);

  const promptPassword = useCallback((options) => {
    setPasswordInput('');
    setShowPw(false);
    return new Promise((resolve) => {
      setModal({ type: 'password', variant: 'warning', ...options, resolve });
    });
  }, []);

  const showError = useCallback((options) => {
    return new Promise((resolve) => {
      setModal({
        type: 'error',
        variant: 'danger',
        title: options.title || 'Operation Failed',
        message: sanitizeUiError(options.message),
        onRetry: options.onRetry,
        resolve,
      });
    });
  }, []);

  const handleConfirmClick = async () => {
    if (busy || !modal) return;
    if (modal.type === 'password') {
      if (!passwordInput.trim()) return;
      if (modal.onConfirm) {
        setBusy(true);
        try {
          await modal.onConfirm(passwordInput);
          modal.resolve?.(passwordInput);
          setModal(null);
          setPasswordInput('');
        } catch (err) {
          setBusy(false);
          setModal(null);
          showError({
            title: 'Authentication Failed',
            message: err.response?.data?.detail || err.message,
          });
          return;
        } finally {
          setBusy(false);
        }
      } else {
        modal.resolve?.(passwordInput);
        setModal(null);
        setPasswordInput('');
      }
      return;
    }

    if (modal.onConfirm) {
      setBusy(true);
      try {
        await modal.onConfirm();
        modal.resolve?.(true);
        setModal(null);
      } catch (err) {
        setBusy(false);
        const retryFn = modal.onConfirm;
        setModal(null);
        showError({
          title: modal.errorTitle || 'Action Failed',
          message: err.response?.data?.detail || err.message,
          onRetry: modal.allowRetry ? retryFn : undefined,
        });
        return;
      } finally {
        setBusy(false);
      }
    } else {
      modal.resolve?.(true);
      setModal(null);
    }
  };

  const styles = getVariantStyles(isDark);
  const variantCfg = styles[modal?.variant || 'confirm'] || styles.confirm;
  const IconComp = modal?.icon || variantCfg.Icon;

  return (
    <UIContext.Provider value={{ confirm, promptPassword, showError, toast }}>
      {children}

      {/* Toast Notifications */}
      <div className="fixed top-5 right-5 z-[60] flex flex-col gap-2.5 max-w-sm w-full pointer-events-none">
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, x: 40, scale: 0.95 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 40, scale: 0.95 }}
              transition={{ type: 'spring', stiffness: 360, damping: 28 }}
              className={`pointer-events-auto rounded-2xl border p-4 shadow-xl backdrop-blur-xl flex items-start gap-3 ${
                isDark
                  ? 'bg-[#0B101D]/95 border-cyan-400/25 text-slate-100'
                  : 'bg-white/95 border-violet-200 text-slate-900 shadow-[0_12px_32px_rgba(91,33,182,0.14)]'
              }`}
            >
              {t.type === 'success' ? (
                <CheckCircle2 className="w-5 h-5 text-emerald-500 shrink-0 mt-0.5" />
              ) : t.type === 'error' ? (
                <XCircle className="w-5 h-5 text-rose-500 shrink-0 mt-0.5" />
              ) : (
                <Info
                  className={`w-5 h-5 shrink-0 mt-0.5 ${
                    isDark ? 'text-cyan-400' : 'text-[#5B21B6]'
                  }`}
                />
              )}
              <div className="flex-1 min-w-0">
                {t.title && <p className="text-sm font-semibold">{t.title}</p>}
                {t.message && (
                  <p className={`text-xs mt-0.5 ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                    {t.message}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => dismissToast(t.id)}
                className={`p-1 rounded-lg transition cursor-pointer ${
                  isDark
                    ? 'hover:bg-cyan-400/10 text-slate-400 hover:text-white'
                    : 'hover:bg-violet-50 text-slate-400 hover:text-violet-700'
                }`}
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>

      {/* Custom Confirmation / Password / Error Modal */}
      <AnimatePresence>
        {modal && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 backdrop-blur-md p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) closeModal();
            }}
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.92, y: 18 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.94, y: 12 }}
              transition={{ type: 'spring', stiffness: 360, damping: 28 }}
              className={`relative w-full ${
                modal.emailPreview ? 'max-w-xl' : 'max-w-md'
              } rounded-3xl p-[1.5px] ${
                isDark
                  ? 'shadow-[0_24px_80px_rgba(0,0,0,0.8)]'
                  : 'shadow-[0_24px_64px_rgba(91,33,182,0.22)]'
              }`}
              style={{
                background: isDark
                  ? 'linear-gradient(135deg, rgba(34,211,238,0.85) 0%, rgba(167,139,250,0.75) 55%, rgba(236,72,153,0.7) 100%)'
                  : 'linear-gradient(135deg, rgba(91,33,182,0.85) 0%, rgba(139,92,246,0.9) 55%, rgba(79,70,229,0.75) 100%)',
              }}
            >
              <div
                className={`rounded-[22px] backdrop-blur-xl overflow-hidden ${
                  isDark ? 'bg-[#0B101D]/95 text-white' : 'bg-white/95 text-slate-900'
                }`}
              >
                {/* Top Animated Accent Strip */}
                <motion.div
                  initial={{ scaleX: 0 }}
                  animate={{ scaleX: 1 }}
                  transition={{ duration: 0.35, ease: 'easeOut' }}
                  className="h-1 w-full origin-left"
                  style={{
                    background: isDark
                      ? 'linear-gradient(90deg, #22D3EE 0%, #A78BFA 100%)'
                      : 'linear-gradient(90deg, #5B21B6 0%, #8B5CF6 100%)',
                  }}
                />

                <div className="p-6 space-y-5">
                  {/* Header */}
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex items-center gap-3.5">
                      <motion.div
                        initial={{ scale: 0.7, rotate: -10 }}
                        animate={{ scale: 1, rotate: 0 }}
                        transition={{ type: 'spring', stiffness: 420, damping: 20, delay: 0.05 }}
                        className={`w-11 h-11 rounded-2xl flex items-center justify-center shrink-0 ${variantCfg.iconBg}`}
                      >
                        <IconComp className="w-5 h-5" />
                      </motion.div>
                      <div>
                        <h3 className="text-base font-bold tracking-tight leading-snug">
                          {modal.title}
                        </h3>
                        {modal.subtitle && (
                          <p className={`text-xs mt-0.5 ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                            {modal.subtitle}
                          </p>
                        )}
                      </div>
                    </div>
                    <motion.button
                      whileHover={{ rotate: 90 }}
                      transition={{ duration: 0.18 }}
                      type="button"
                      disabled={busy}
                      onClick={closeModal}
                      aria-label="Close modal"
                      className={`p-1.5 rounded-xl transition cursor-pointer disabled:opacity-40 ${
                        isDark
                          ? 'text-slate-400 hover:bg-cyan-400/10 hover:text-cyan-300'
                          : 'text-slate-400 hover:bg-violet-50 hover:text-violet-700'
                      }`}
                    >
                      <X className="w-4 h-4" />
                    </motion.button>
                  </div>

                  {/* Body Message */}
                  {modal.message && (
                    <p
                      className={`text-sm leading-relaxed pl-[58px] -mt-1 ${
                        isDark ? 'text-slate-300' : 'text-slate-600'
                      }`}
                    >
                      {modal.message}
                    </p>
                  )}

                  {/* Email Send Preview Block */}
                  {modal.emailPreview && (
                    <div
                      className={`rounded-2xl border p-4 space-y-2.5 text-xs ${
                        isDark
                          ? 'bg-[#0F172A]/90 border-cyan-400/20 text-slate-200'
                          : 'bg-violet-50/50 border-violet-200 text-slate-700'
                      }`}
                    >
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                        <div>
                          <span className="text-slate-400 block">Sender Account</span>
                          <span className="font-semibold">{modal.emailPreview.senderAccount}</span>
                        </div>
                        <div>
                          <span className="text-slate-400 block">Recipient</span>
                          <span className="font-semibold">{modal.emailPreview.recipient}</span>
                        </div>
                        <div>
                          <span className="text-slate-400 block">Subject</span>
                          <span className="font-semibold">{modal.emailPreview.subject}</span>
                        </div>
                        <div>
                          <span className="text-slate-400 block">Reply Tone</span>
                          <span className="font-semibold">{modal.emailPreview.tone}</span>
                        </div>
                      </div>
                      <div
                        className={`pt-2.5 border-t ${
                          isDark ? 'border-cyan-400/15' : 'border-violet-200/80'
                        }`}
                      >
                        <span className="text-slate-400 block mb-1.5">Response Preview</span>
                        <div
                          className={`p-3 rounded-xl border whitespace-pre-wrap max-h-40 overflow-y-auto ${
                            isDark
                              ? 'bg-[#080D1A] border-cyan-400/15 text-slate-200'
                              : 'bg-white border-violet-200 text-slate-800'
                          }`}
                        >
                          {modal.emailPreview.body}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Warning Banner */}
                  {modal.warning && (
                    <div
                      className={`p-3 rounded-xl border text-xs flex items-start gap-2 ${
                        isDark
                          ? 'bg-amber-400/10 border-amber-400/30 text-amber-200'
                          : 'bg-amber-50 border-amber-200 text-amber-900'
                      }`}
                    >
                      <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0 mt-0.5" />
                      <span>{modal.warning}</span>
                    </div>
                  )}

                  {/* Password Input */}
                  {modal.type === 'password' && (
                    <div className="relative">
                      <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                      <input
                        type={showPw ? 'text' : 'password'}
                        autoFocus
                        value={passwordInput}
                        onChange={(e) => setPasswordInput(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') handleConfirmClick();
                        }}
                        placeholder="Enter your login password"
                        className={`w-full pl-10 pr-10 py-2.5 text-sm rounded-xl border focus:outline-none transition ${
                          isDark
                            ? 'bg-[#0F172A]/90 border-cyan-400/25 text-white focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400/50'
                            : 'bg-violet-50/40 border-violet-200 text-slate-900 focus:border-violet-600 focus:ring-1 focus:ring-violet-400/50'
                        }`}
                      />
                      <button
                        type="button"
                        onClick={() => setShowPw(!showPw)}
                        className={`absolute right-3 top-2.5 transition cursor-pointer ${
                          isDark
                            ? 'text-slate-400 hover:text-cyan-300'
                            : 'text-slate-400 hover:text-violet-700'
                        }`}
                      >
                        {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  )}

                  {/* Actions */}
                  <div
                    className={`pt-3 border-t flex items-center justify-end gap-2.5 ${
                      isDark ? 'border-cyan-400/15' : 'border-violet-100'
                    }`}
                  >
                    {modal.type === 'error' ? (
                      <>
                        <motion.button
                          whileHover={{ scale: 1.02 }}
                          whileTap={{ scale: 0.97 }}
                          type="button"
                          onClick={closeModal}
                          className={`px-4 py-2 rounded-xl border text-xs font-medium transition cursor-pointer ${
                            isDark
                              ? 'border-cyan-400/25 text-slate-300 hover:bg-cyan-400/10 hover:text-white'
                              : 'border-violet-200 text-slate-700 hover:bg-violet-50'
                          }`}
                        >
                          Close
                        </motion.button>
                        {modal.onRetry && (
                          <motion.button
                            whileHover={{ scale: 1.02 }}
                            whileTap={{ scale: 0.97 }}
                            type="button"
                            onClick={async () => {
                              const fn = modal.onRetry;
                              setModal(null);
                              await confirm({
                                variant: 'confirm',
                                title: 'Retry Operation',
                                message: 'Retrying the operation now...',
                                onConfirm: fn,
                              });
                            }}
                            className={`px-4 py-2 rounded-xl text-xs font-semibold transition cursor-pointer ${styles.confirm.btn}`}
                          >
                            Retry
                          </motion.button>
                        )}
                      </>
                    ) : (
                      <>
                        <motion.button
                          whileHover={{ scale: 1.02 }}
                          whileTap={{ scale: 0.97 }}
                          type="button"
                          disabled={busy}
                          onClick={closeModal}
                          className={`px-4 py-2 rounded-xl border text-xs font-medium transition cursor-pointer disabled:opacity-40 ${
                            isDark
                              ? 'border-cyan-400/25 text-slate-300 hover:bg-cyan-400/10 hover:text-white'
                              : 'border-violet-200 text-slate-700 hover:bg-violet-50'
                          }`}
                        >
                          {modal.cancelLabel || 'Cancel'}
                        </motion.button>
                        <motion.button
                          whileHover={{ scale: 1.02 }}
                          whileTap={{ scale: 0.97 }}
                          type="button"
                          disabled={busy || (modal.type === 'password' && !passwordInput.trim())}
                          onClick={handleConfirmClick}
                          className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs transition cursor-pointer disabled:opacity-50 ${variantCfg.btn}`}
                        >
                          {busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                          {!busy && modal.confirmIcon}
                          <span>
                            {busy ? modal.loadingText || 'Processing...' : modal.confirmLabel || 'Confirm'}
                          </span>
                        </motion.button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </UIContext.Provider>
  );
}

export function useUI() {
  const ctx = useContext(UIContext);
  if (!ctx) {
    throw new Error('useUI must be used inside UIProvider');
  }
  return ctx;
}
