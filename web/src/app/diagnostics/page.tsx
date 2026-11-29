"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Activity, Cpu, Database, RefreshCw, ShieldCheck } from "lucide-react";
import { DataClassificationBadge, SectionCard, StatusNotice } from "@/components/UiPrimitives";
import { agriApi } from "@/lib/api-client";
import { ensureBrowserModelLoaded, getBrowserModelStatus } from "@/lib/onnx-crop-doctor";
import type { ServiceDiagnosticItem } from "@/lib/types";

function statusTone(status: string): string {
  switch (status) {
    case "connected":
      return "bg-emerald-500/15 text-emerald-800 dark:text-emerald-200";
    case "degraded":
      return "bg-amber-500/15 text-amber-800 dark:text-amber-200";
    case "offline":
      return "bg-red-500/15 text-red-800 dark:text-red-200";
    case "unconfigured":
      return "bg-slate-500/15 text-slate-700 dark:text-slate-300";
    default:
      return "bg-[var(--bg-muted)] text-[var(--text-secondary)]";
  }
}

export default function DiagnosticsPage() {
  const [services, setServices] = useState<ServiceDiagnosticItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [browserOnnx, setBrowserOnnx] = useState(getBrowserModelStatus());

  const loadAll = useCallback(async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const list = await agriApi.getDiagnostics();
      setServices(list);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to reach backend diagnostics endpoint.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleTestService = async (serviceId: string) => {
    setTestingId(serviceId);
    setErrorMsg(null);
    try {
      const updated = await agriApi.testDiagnosticService(serviceId);
      setServices((prev) =>
        prev.some((s) => s.service_id === serviceId)
          ? prev.map((s) => (s.service_id === serviceId ? updated : s))
          : [...prev, updated]
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : `Connection test failed for ${serviceId}.`);
    } finally {
      setTestingId(null);
    }
  };

  return (
    <div className="space-y-4">
      <SectionCard>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="inline-flex items-center gap-2 text-lg font-bold">
              <Activity className="h-5 w-5 text-emerald-700 dark:text-emerald-400" />
              Live Data Source Monitor
            </h1>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Real-time status, source attribution, cache counts, and live connectivity tests for every AgriVoice AI integration.
              API keys and credentials are never exposed.
            </p>
          </div>
          <button
            type="button"
            onClick={loadAll}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-full bg-emerald-800 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh Monitor
          </button>
        </div>
      </SectionCard>

      {errorMsg && <StatusNotice text={errorMsg} tone="error" />}

      {/* Browser Edge ONNX Runtime Card */}
      <SectionCard>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Cpu className="h-4 w-4 text-teal-700 dark:text-teal-400" />
              <h2 className="text-sm font-bold">Browser Edge ONNX Runtime (Client WASM)</h2>
              <DataClassificationBadge classification={browserOnnx.modelLoaded ? "REAL LOCAL AI INFERENCE" : "UNAVAILABLE"} />
            </div>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              MobileNetV3-Small (`crop_doctor_model.onnx`, {browserOnnx.numClasses || 35} classes). Held-out accuracy: ~63.53% top-1.
            </p>
            {browserOnnx.loadError && (
              <p className="mt-1 text-xs text-red-600 dark:text-red-400">Error: {browserOnnx.loadError}</p>
            )}
          </div>
          <button
            type="button"
            onClick={async () => {
              setTestingId("browser_onnx");
              await ensureBrowserModelLoaded();
              setBrowserOnnx(getBrowserModelStatus());
              setTestingId(null);
            }}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-3.5 py-1.5 text-xs font-bold hover:border-emerald-700"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${testingId === "browser_onnx" ? "animate-spin" : ""}`} />
            Test Browser ONNX
          </button>
        </div>
      </SectionCard>

      {/* Backend Services Grid */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {services.map((svc) => (
          <SectionCard key={svc.service_id}>
            <div className="flex items-start justify-between gap-2">
              <div>
                <h2 className="inline-flex items-center gap-1.5 text-sm font-bold">
                  <Database className="h-4 w-4 text-emerald-700 dark:text-emerald-400" />
                  {svc.service_name}
                </h2>
                <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{svc.data_source}</p>
              </div>
              <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${statusTone(svc.connection_status)}`}>
                {svc.connection_status}
              </span>
            </div>

            <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 rounded-2xl bg-[var(--bg-muted)] p-3 text-[11px]">
              <div>
                <dt className="text-[var(--text-secondary)]">API Response Status</dt>
                <dd className="font-bold">{svc.api_response_status || "Untested"}</dd>
              </div>
              <div>
                <dt className="text-[var(--text-secondary)]">Records Retrieved</dt>
                <dd className="font-bold">{svc.records_retrieved}</dd>
              </div>
              <div>
                <dt className="text-[var(--text-secondary)]">Cache Status</dt>
                <dd className="font-semibold">{svc.cache_status}</dd>
              </div>
              <div>
                <dt className="text-[var(--text-secondary)]">Last Successful Request</dt>
                <dd className="font-semibold">
                  {svc.last_successful_request ? svc.last_successful_request.slice(0, 19).replace("T", " ") : "None yet"}
                </dd>
              </div>
              <div className="col-span-2">
                <dt className="text-[var(--text-secondary)]">Last Successful Data Update</dt>
                <dd className="font-semibold">
                  {svc.last_successful_data_update ? svc.last_successful_data_update.slice(0, 19).replace("T", " ") : "No live update yet"}
                </dd>
              </div>
              {svc.last_error && (
                <div className="col-span-2">
                  <dt className="text-red-700 dark:text-red-300">Last Error</dt>
                  <dd className="font-medium text-red-700 dark:text-red-300">{svc.last_error}</dd>
                </div>
              )}
              {svc.extra_notes && (
                <div className="col-span-2">
                  <dt className="text-[var(--text-secondary)]">Notes</dt>
                  <dd>{svc.extra_notes}</dd>
                </div>
              )}
            </dl>

            <div className="mt-3 flex justify-end">
              <button
                type="button"
                disabled={testingId === svc.service_id}
                onClick={() => handleTestService(svc.service_id)}
                className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-3.5 py-1.5 text-xs font-bold hover:border-emerald-700 disabled:opacity-50"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                {testingId === svc.service_id ? "Testing…" : "Test Connection"}
              </button>
            </div>
          </SectionCard>
        ))}
      </div>
    </div>
  );
}
