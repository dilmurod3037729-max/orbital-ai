# Orbital AI v3.0 — Distributed GPU Cluster

## Yagona Installer

Bitta MSI installer — o'rnatishda **Admin** yoki **Worker** rolini tanlaysiz.

### Installer Yaratish

```bash
python build_msi.py bdist_msi
```

Natija: `dist/OrbitalAI-3.0-win64.msi`

---

## O'rnatish

### 1. MSI ni ishga tushiring

Ikki xil rol:

| Rol | Tavsif | Parol |
|-----|--------|-------|
| **Admin** | Klaster boshqaruvi, Dashboard, Model deploy | ✅ Parol talab qilinadi |
| **Worker** | GPU resurs ulashing, auto-connect | ❌ Parolsiz |

### 2. Admin (Asosiy kompyuter)

1. `OrbitalAI.exe` ishga tushiring
2. **"ADMIN"** tugmasini bosing
3. Birinchi marta — admin parolni o'rnating
4. Parolni kiriting → **"INITIALIZE CLUSTER"**
5. Dashboard avtomatik ochiladi: `http://localhost:8501`

### 3. Worker (Qo'shimcha kompyuterlar)

1. `OrbitalAI.exe` ishga tushiring
2. **"WORKER"** tugmasini bosing
3. **Auto-discovery**: Admin avtomatik topiladi (bir tarmoqda)
4. Yoki Admin IP va Token qo'lda kiriting
5. **"ULANISH"** tugmasini bosing

---

## Arxitektura

```
Admin (192.168.1.50)              Worker (192.168.1.51)
┌──────────────────┐              ┌──────────────────┐
│ Ray Head Node    │◄────────────►│ Ray Worker       │
│ Orchestrator     │   Token Auth │ GPU Resources    │
│ Dashboard :8501  │              │ Heartbeat 15s    │
│ Discovery :9876  │◄─UDP Broadcast│ Auto-Reconnect  │
└──────────────────┘              └──────────────────┘
```

### Asosiy Xususiyatlar

- **Auto-Discovery** — Worker tarmoqda Admin'ni avtomatik topadi (UDP broadcast)
- **Token Security** — Workerlar faqat to'g'ri token bilan ulana oladi
- **Heartbeat** — Har 15 sekundda worker holat signali
- **Auto-Reconnect** — Uzilsa avtomatik qayta ulanadi
- **Worker GUI** — Premium dark-theme GUI (console emas)
- **VRAM Monitoring** — Real-time GPU va VRAM holati
- **LLM Deploy** — Klaster VRAM ga mos model tanlash va deploy

---

## Fayl Tuzilishi

| Fayl | Vazifa |
|------|--------|
| `orbital_launcher.py` | Yagona entry point — rol tanlash |
| `auth_manager.py` | Admin parol + cluster token |
| `discovery_service.py` | UDP auto-discovery (port 9876) |
| `launcher_gui.py` | Admin GUI (cluster boshqaruv) |
| `worker_gui.py` | Worker GUI (GPU monitoring) |
| `worker_agent.py` | Worker Ray agent (console mode) |
| `cluster_orchestrator.py` | Ray Serve orchestrator |
| `web_dashboard.py` | Dashboard server (FastAPI) |
| `build_msi.py` | MSI installer build script |
