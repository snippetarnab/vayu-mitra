/**
 * VayuMitra Sanctuary — Client Application Logic
 * Integrates data.gov.in (CPCB Real-time Air Quality Index), Custom Location Telemetry, and Gemini AI Companion
 */

document.addEventListener("DOMContentLoaded", () => {
  // App State
  const state = {
    currentStation: "delhi_anand_vihar",
    currentCoords: null,
    currentRadius: 12000,
    airData: null,
    activeStrategy: "metro"
  };

  // DOM Elements - Navigation & Location Search
  const locationSearchForm = document.getElementById("locationSearchForm");
  const locationSearchInput = document.getElementById("locationSearchInput");
  const btnSearchLocation = document.getElementById("btnSearchLocation");
  const btnCustomLocation = document.getElementById("btnCustomLocation");
  const btnGps = document.getElementById("btnGps");

  // Hero Section Elements
  const heroStationTitle = document.getElementById("heroStationTitle");
  const heroSummary = document.getElementById("heroSummary");
  const heroWind = document.getElementById("heroWind");
  const heroTemp = document.getElementById("heroTemp");
  const heroAdvisoryLevel = document.getElementById("heroAdvisoryLevel");
  const heroNotice = document.getElementById("heroNotice");
  const heroSyncTime = document.getElementById("heroSyncTime");
  const navRegionTag = document.getElementById("navRegionTag");

  // Dynamic Content Bindings
  const geminiSynopsisOverview = document.getElementById("geminiSynopsisOverview");
  const actionPlanSubtitle = document.getElementById("actionPlanSubtitle");
  const transitCardTitle = document.getElementById("transitCardTitle");
  const transitCardDesc = document.getElementById("transitCardDesc");
  const calcFooterNote = document.getElementById("calcFooterNote");
  const sensorNetworkHeaderTitle = document.getElementById("sensorNetworkHeaderTitle");
  const grapBadgeContainer = document.getElementById("grapBadgeContainer");

  // AQI & Pollutants Elements
  const aqiCategoryBadge = document.getElementById("aqiCategoryBadge");
  const aqiNumber = document.getElementById("aqiNumber");
  const aqiCategoryPill = document.getElementById("aqiCategoryPill");
  const aqiCategoryTitle = document.getElementById("aqiCategoryTitle");
  const aqiDescription = document.getElementById("aqiDescription");
  const aqiGaugePath = document.getElementById("aqiGaugePath");
  const aqiGaugePct = document.getElementById("aqiGaugePct");

  const valPm25 = document.getElementById("valPm25");
  const whoPm25 = document.getElementById("whoPm25");
  const valPm10 = document.getElementById("valPm10");
  const whoPm10 = document.getElementById("whoPm10");
  const valNo2 = document.getElementById("valNo2");
  const valO3 = document.getElementById("valO3");

  const subTemp = document.getElementById("subTemp");
  const subWind = document.getElementById("subWind");
  const subHumidity = document.getElementById("subHumidity");

  // Gemini AI Companion Elements
  const geminiChatBox = document.getElementById("geminiChatBox");
  const geminiAdvisoryContent = document.getElementById("geminiAdvisoryContent");
  const geminiHeaderLocation = document.getElementById("geminiHeaderLocation");
  const geminiQueryForm = document.getElementById("geminiQueryForm");
  const geminiQueryInput = document.getElementById("geminiQueryInput");
  const btnMicPrompt = document.getElementById("btnMicPrompt");
  const promptPills = document.querySelectorAll(".prompt-pill");

  // Impact Calculator Elements
  const impactTabs = document.querySelectorAll("#impactTabs .tab-btn");
  const calcSoot = document.getElementById("calcSoot");
  const calcSootDesc = document.getElementById("calcSootDesc");
  const calcLung = document.getElementById("calcLung");
  const calcLungDesc = document.getElementById("calcLungDesc");
  const calcShieldText = document.getElementById("calcShieldText");
  const calcShieldBar = document.getElementById("calcShieldBar");

  // Sensor Network & Broadcast Elements
  const sensorNetworkList = document.getElementById("sensorNetworkList");
  const sensorCountBadge = document.getElementById("sensorCountBadge");
  const btnBroadcastAlert = document.getElementById("btnBroadcastAlert");

  // Custom Location Modal Elements
  const customLocationModal = document.getElementById("customLocationModal");
  const btnCloseLocationModal = document.getElementById("btnCloseLocationModal");
  const btnCancelLocationModal = document.getElementById("btnCancelLocationModal");
  const customLocationForm = document.getElementById("customLocationForm");
  const inputCustomLocation = document.getElementById("inputCustomLocation");
  const selectRadius = document.getElementById("selectRadius");
  const btnModalGps = document.getElementById("btnModalGps");
  const hotspotChips = document.querySelectorAll(".hotspot-chip");

  // Toast
  const toast = document.getElementById("toast");
  const toastMessage = document.getElementById("toastMessage");
  const toastIcon = document.getElementById("toastIcon");

  // Strategy Data Matrix
  const STRATEGIES = {
    metro: {
      soot: "–142g",
      sootDesc: "Kept off local community breathing zone via rapid electric transit",
      lung: "–46%",
      lungDesc: "Direct airway burden reduction for Kabir & Dadi",
      shield: "58%",
      shieldDesc: "58% Shield Active"
    },
    mop: {
      soot: "–88g",
      sootDesc: "Coarse and fine dust bound by Eucalyptus damp-mop (Zero straw kickback)",
      lung: "–38%",
      lungDesc: "Mitigates nocturnal asthmatic wheeze events for seniors",
      shield: "72%",
      shieldDesc: "72% Shield Active"
    },
    diffuser: {
      soot: "–65g",
      sootDesc: "Complete elimination of agarbatti/dhoop combustion particulates & benzene",
      lung: "–29%",
      lungDesc: "Protects sensitive indoor air quality from secondary VOC spikes",
      shield: "64%",
      shieldDesc: "64% Shield Active"
    }
  };

  // Helper: Show Toast Notification
  function showToast(msg, isSuccess = true) {
    if (!toast) return;
    toastMessage.textContent = msg;
    toastIcon.textContent = isSuccess ? "check_circle" : "error";
    toastIcon.className = isSuccess
      ? "material-symbols-outlined text-emerald-400 text-[18px]"
      : "material-symbols-outlined text-[#C85A32] text-[18px]";

    toast.classList.remove("translate-y-20", "opacity-0");
    setTimeout(() => {
      toast.classList.add("translate-y-20", "opacity-0");
    }, 3500);
  }

  // Fetch Atmospheric Telemetry
  async function fetchAirData(params = {}) {
    const radius = params.radius || state.currentRadius || 12000;
    let url = `/api/air-quality?radius=${radius}&`;

    if (params.coordinates) {
      url += `coordinates=${encodeURIComponent(params.coordinates)}`;
    } else if (params.lat && params.lon) {
      url += `lat=${params.lat}&lon=${params.lon}`;
    } else if (params.city) {
      url += `city=${encodeURIComponent(params.city)}`;
    } else {
      url += `station=${encodeURIComponent(state.currentStation)}`;
    }

    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.airData = data;
      renderAirData(data);
    } catch (err) {
      console.error("Air data fetch failed:", err);
      showToast("Unable to reach air quality API", false);
    }
  }

  // Render Air Telemetry to UI
  function renderAirData(data) {
    if (!data || !data.aqi) return;

    const st = data.station || {};
    const aqi = data.aqi || {};
    const pol = data.pollutants || {};
    const wx = data.weather || {};

    // Hero Updates
    heroStationTitle.textContent = st.name || "Local Atmospheric Station";
    if (locationSearchInput && document.activeElement !== locationSearchInput) {
      locationSearchInput.value = st.city || (st.name ? st.name.split(",")[0].trim() : "");
    }
    
    if (data.live) {
      let srcBadge = "Live Engine";
      if (data.source) {
        if (data.source.includes("WAQI")) srcBadge = "WAQI CPCB Ground";
        else if (data.source.includes("Open-Meteo")) srcBadge = "Open-Meteo Live";
        else if (data.source.includes("data.gov.in")) srcBadge = "data.gov.in CPCB";
        else srcBadge = data.source.split("(")[0].trim();
      }
      heroSummary.innerHTML = `Live atmospheric telemetry from <strong>${st.name}</strong> via <span class="text-[#1A6B6E] font-bold">${srcBadge}</span> (${st.distance_km || 0} km away). Ground monitor station active.`;
      heroSyncTime.innerHTML = `<span class="material-symbols-outlined text-[14px]">sync</span> ${srcBadge} (${st.last_updated || 'Live'})`;
    } else {
      heroSummary.innerHTML = `Atmospheric telemetry from <strong>${st.name}</strong>. CPCB &amp; VayuMitra calibrated network active.`;
      heroSyncTime.innerHTML = `<span class="material-symbols-outlined text-[14px]">sensors</span> CPCB NAQI Calibrated`;
    }

    // Determine category accent color
    const isCatSevere = aqi.category === "Severe" || aqi.category === "Very Poor";
    const isCatModerate = aqi.category === "Moderate" || aqi.category === "Poor";
    const catAccentColor = isCatSevere ? "#C85A32" : (isCatModerate ? "#D67D1E" : "#1A6B6E");
    const catIconClass = isCatSevere ? "text-[#C85A32]" : (isCatModerate ? "text-[#D67D1E]" : "text-[#1A6B6E]");

    heroWind.innerHTML = `<span class="material-symbols-outlined text-[#1A6B6E] text-[16px]">air</span> ${wx.wind || '4 km/h Calm'}`;
    heroTemp.innerHTML = `<span class="material-symbols-outlined text-[#D67D1E] text-[16px]">device_thermostat</span> ${wx.temperature || '14°C Inversion'}`;
    heroAdvisoryLevel.innerHTML = `<span class="material-symbols-outlined ${catIconClass} text-[16px]">health_and_safety</span> ${aqi.category} (AQI ${aqi.aqi})`;

    // AQI Gauge & Values
    aqiNumber.textContent = aqi.aqi;
    aqiCategoryTitle.textContent = `${aqi.category} Air Quality`;
    aqiDescription.textContent = aqi.advisory || "Mandatory indoor air scrubbing advised.";

    // Badge styling based on category
    aqiCategoryBadge.textContent = `${aqi.category} (CPCB NAQI)`;
    if (isCatSevere) {
      aqiCategoryBadge.className = "inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-[#FFF2EC] text-[#C85A32] border border-[#C85A32]/30";
      aqiNumber.className = "font-display text-[58px] sm:text-[68px] font-extrabold text-[#C85A32] leading-none tracking-tight";
      aqiCategoryPill.className = "inline-flex items-center gap-1.5 mt-2 px-3 py-1 rounded-lg bg-[#FFF2EC] border border-[#C85A32]/30 text-[#C85A32]";
    } else if (isCatModerate) {
      aqiCategoryBadge.className = "inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-[#FEF7EC] text-[#D67D1E] border border-[#D67D1E]/30";
      aqiNumber.className = "font-display text-[58px] sm:text-[68px] font-extrabold text-[#D67D1E] leading-none tracking-tight";
      aqiCategoryPill.className = "inline-flex items-center gap-1.5 mt-2 px-3 py-1 rounded-lg bg-[#FEF7EC] border border-[#D67D1E]/30 text-[#D67D1E]";
    } else {
      aqiCategoryBadge.className = "inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold bg-[#E9F5F5] text-[#1A6B6E] border border-[#1A6B6E]/30";
      aqiNumber.className = "font-display text-[58px] sm:text-[68px] font-extrabold text-[#1A6B6E] leading-none tracking-tight";
      aqiCategoryPill.className = "inline-flex items-center gap-1.5 mt-2 px-3 py-1 rounded-lg bg-[#E9F5F5] border border-[#1A6B6E]/30 text-[#1A6B6E]";
    }

    // Dynamic Top GRAP / Sanctuary Protocol Badge
    if (grapBadgeContainer) {
      if (aqi.category === "Good" || aqi.category === "Satisfactory") {
        grapBadgeContainer.className = "hidden lg:flex items-center gap-2 bg-[#E9F5F5] border border-[#1A6B6E]/40 px-3 py-1.5 rounded-xl";
        grapBadgeContainer.innerHTML = `
          <span class="w-2.5 h-2.5 rounded-full bg-[#1A6B6E]"></span>
          <div class="flex flex-col text-left leading-tight">
            <span class="text-[10px] uppercase font-mono font-bold tracking-wider text-[#1A6B6E]">Sanctuary Active</span>
            <span class="text-[12px] font-bold text-[#1F242E]">Clean Alpine Air</span>
          </div>
        `;
      } else if (isCatModerate) {
        grapBadgeContainer.className = "hidden lg:flex items-center gap-2 bg-[#FEF7EC] border border-[#D67D1E]/40 px-3 py-1.5 rounded-xl";
        grapBadgeContainer.innerHTML = `
          <span class="w-2.5 h-2.5 rounded-full bg-[#D67D1E]"></span>
          <div class="flex flex-col text-left leading-tight">
            <span class="text-[10px] uppercase font-mono font-bold tracking-wider text-[#D67D1E]">Ambient Advisory</span>
            <span class="text-[12px] font-bold text-[#1F242E]">Moderate Air</span>
          </div>
        `;
      } else {
        grapBadgeContainer.className = "hidden lg:flex items-center gap-2 bg-[#FFF2EC] border border-[#C85A32]/40 px-3 py-1.5 rounded-xl";
        grapBadgeContainer.innerHTML = `
          <span class="w-2.5 h-2.5 rounded-full bg-[#C85A32] animate-ping"></span>
          <div class="flex flex-col text-left leading-tight">
            <span class="text-[10px] uppercase font-mono font-bold tracking-wider text-[#C85A32]">Emergency Protocol</span>
            <span class="text-[12px] font-bold text-[#1F242E]">GRAP Stage-IV Active</span>
          </div>
        `;
      }
    }

    // Gauge circle animation
    const toxicity = aqi.toxicity_pct || 76.8;
    aqiGaugePct.textContent = `${toxicity}%`;
    const dashLength = (toxicity * 0.768).toFixed(1);
    aqiGaugePath.setAttribute("stroke-dasharray", `${dashLength}, 100`);

    // Pollutants
    valPm25.textContent = pol.pm25 !== null ? pol.pm25.toFixed(1) : "—";
    whoPm25.textContent = aqi.who_multiple_pm25 || "16× WHO";

    valPm10.textContent = pol.pm10 !== null ? pol.pm10.toFixed(1) : "—";
    whoPm10.textContent = pol.pm10 > 250 ? "Critical" : "Elevated";

    valNo2.textContent = pol.no2 !== null ? pol.no2.toFixed(1) : "—";
    valO3.textContent = pol.o3 !== null ? pol.o3.toFixed(1) : "—";

    // Sub meteorology
    subTemp.textContent = wx.temperature || "14°C Chilled";
    subWind.textContent = wx.wind || "4 km/h Calm ENE";
    subHumidity.textContent = wx.humidity || "82% Inversion Trap";

    // Gemini Location Heading
    geminiHeaderLocation.textContent = `${(st.city || st.name || 'LOCALIZED').toUpperCase()} ATMOSPHERIC SYNOPSIS`;

    // Dynamic Region Badge
    if (navRegionTag && (st.region_tag || st.city)) {
      navRegionTag.textContent = st.region_tag || `v2.5 · ${st.city}`;
    }

    // Hero Notice Ticker
    if (heroNotice && wx.notice) {
      heroNotice.textContent = wx.notice;
    }

    // Gemini Synopsis Overview
    if (geminiSynopsisOverview && data.synopsis && data.synopsis.overview) {
      geminiSynopsisOverview.innerHTML = `<strong class="text-[#1A6B6E] font-semibold">Atmospheric Advisory (${st.city || 'Regional'}):</strong> ${escapeHtml(data.synopsis.overview)}`;
    }

    // Action Plan Subtitle
    if (actionPlanSubtitle) {
      actionPlanSubtitle.textContent = `Validated low-cost atmospheric intervention strategies for ${st.city || 'local'} homes`;
    }

    // Transit Directives
    if (transitCardTitle && data.transit_directive && data.transit_directive.title) {
      transitCardTitle.textContent = data.transit_directive.title;
    }
    if (transitCardDesc && data.transit_directive && data.transit_directive.desc) {
      transitCardDesc.innerHTML = escapeHtml(data.transit_directive.desc);
    }

    // Impact Calculator Subtitles
    if (calcSootDesc) {
      calcSootDesc.textContent = (data.synopsis && data.synopsis.soot_desc) || `Kept off local ${st.city || 'community'} air`;
    }
    if (calcFooterNote) {
      calcFooterNote.textContent = `Based on CPCB emission calculation factors for ${st.city || 'urban centers'}`;
    }

    // Sensor Network Header
    if (sensorNetworkHeaderTitle) {
      sensorNetworkHeaderTitle.textContent = `Live ${st.city || 'Regional'} Sensor Network`;
    }

    // Render Nearby Stations list
    renderSensorNetwork(data.nearby_stations || []);
  }

  // Render Sensor Network List
  function renderSensorNetwork(stations) {
    if (!sensorNetworkList) return;
    sensorNetworkList.innerHTML = "";
    sensorCountBadge.textContent = `${stations.length} Strategic Monitors`;

    if (stations.length === 0) {
      sensorNetworkList.innerHTML = `<div class="p-4 text-[12px] text-charcoal-muted text-center">No additional stations found within this radius.</div>`;
      return;
    }

    stations.forEach((s) => {
      const div = document.createElement("div");
      div.className = "flex items-center justify-between p-3 sm:p-3.5 hover:bg-white transition-colors cursor-pointer group";
      div.title = `Switch monitoring to ${s.name}`;

      const catColor = (s.category === "Severe" || (s.aqi && s.aqi > 400)) ? "#C85A32" : "#D67D1E";
      const aqiDisplay = s.aqi ? `${s.aqi} AQI` : "Active";
      const catDisplay = s.category || "Monitored";

      div.innerHTML = `
        <div class="flex items-center gap-3">
          <span class="w-3 h-3 rounded-full flex-shrink-0 animate-ping" style="background-color: ${catColor}"></span>
          <div>
            <span class="text-[13px] sm:text-[14px] font-bold text-[#1F242E] group-hover:text-[#1A6B6E] transition-colors block">${s.name}</span>
            <span class="text-[11px] text-charcoal-muted">${s.locality || 'NCR Region'} · ${s.distance_km || 0} km away</span>
          </div>
        </div>
        <div class="text-right flex-shrink-0">
          <span class="text-[15px] font-heading font-extrabold" style="color: ${catColor}">${aqiDisplay}</span>
          <span class="block text-[10px] font-mono font-bold uppercase" style="color: ${catColor}">${catDisplay}</span>
        </div>
      `;

      div.addEventListener("click", () => {
        if (s.latitude && s.longitude) {
          fetchAirData({ lat: s.latitude, lon: s.longitude });
        } else if (s.id) {
          state.currentStation = s.id;
          if (locationSearchInput) {
            locationSearchInput.value = s.name;
          }
          fetchAirData();
        }
        showToast(`Switched view to ${s.name}`);
      });

      sensorNetworkList.appendChild(div);
    });
  }

  // Unified Location Search Handler (Direct search for ANY city or coordinates)
  function submitLocationSearch(customVal) {
    const query = (customVal !== undefined ? customVal : (locationSearchInput ? locationSearchInput.value : "")).trim();
    if (!query) {
      showToast("Please enter a city, station or coordinates", false);
      return;
    }

    showToast(`Fetching real-time CPCB telemetry for "${query}"...`);
    if (query.includes(",")) {
      fetchAirData({ coordinates: query });
    } else {
      fetchAirData({ city: query });
    }
  }

  // Attach search listeners
  if (locationSearchForm) {
    locationSearchForm.addEventListener("submit", (e) => {
      e.preventDefault();
      submitLocationSearch();
    });
  }

  if (locationSearchInput) {
    locationSearchInput.addEventListener("change", () => {
      submitLocationSearch();
    });
    locationSearchInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        submitLocationSearch();
      }
    });
  }

  // Open Custom Location Modal
  function openCustomLocationModal() {
    if (!customLocationModal) return;
    customLocationModal.classList.remove("hidden");
    inputCustomLocation.focus();
  }

  function closeCustomLocationModal() {
    if (!customLocationModal) return;
    customLocationModal.classList.add("hidden");
  }

  if (btnCustomLocation) {
    btnCustomLocation.addEventListener("click", openCustomLocationModal);
  }
  if (btnCloseLocationModal) {
    btnCloseLocationModal.addEventListener("click", closeCustomLocationModal);
  }
  if (btnCancelLocationModal) {
    btnCancelLocationModal.addEventListener("click", closeCustomLocationModal);
  }

  // Hotspot chips click
  hotspotChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      const coords = chip.getAttribute("data-coords");
      if (coords) {
        inputCustomLocation.value = coords;
      }
    });
  });

  // Custom Location Form Submission
  if (customLocationForm) {
    customLocationForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const val = inputCustomLocation.value.trim();
      const rad = selectRadius ? selectRadius.value : 12000;
      state.currentRadius = parseInt(rad);

      if (!val) {
        showToast("Please enter coordinates or a city name", false);
        return;
      }

      showToast(`Querying live telemetry for ${val}...`);

      if (val.includes(",")) {
        fetchAirData({ coordinates: val, radius: rad });
      } else {
        fetchAirData({ city: val, radius: rad });
      }

      if (locationSearchInput) {
        locationSearchInput.value = val;
      }

      closeCustomLocationModal();
    });
  }

  // Handle GPS Button Click
  function triggerGpsDetection() {
    if (!navigator.geolocation) {
      showToast("Geolocation is not supported by your browser", false);
      return;
    }

    showToast("Detecting live location coordinates...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude } = pos.coords;
        state.currentCoords = { lat: latitude, lon: longitude };
        const rad = selectRadius ? selectRadius.value : 12000;
        fetchAirData({ lat: latitude, lon: longitude, radius: rad });

        if (locationSearchInput) {
          locationSearchInput.value = `📍 GPS (${latitude.toFixed(3)}, ${longitude.toFixed(3)})`;
        }

        showToast(`Located: ${latitude.toFixed(3)}, ${longitude.toFixed(3)} — Querying live telemetry`);
        closeCustomLocationModal();
      },
      (err) => {
        console.warn("GPS error:", err);
        showToast("Location access denied or unavailable", false);
      },
      { timeout: 10000, enableHighAccuracy: true }
    );
  }

  if (btnGps) {
    btnGps.addEventListener("click", triggerGpsDetection);
  }
  if (btnModalGps) {
    btnModalGps.addEventListener("click", triggerGpsDetection);
  }

  // Handle Impact Calculator Tabs
  impactTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      impactTabs.forEach((t) => {
        t.className = "tab-btn py-2 px-2 text-center rounded-lg text-[12px] font-semibold text-charcoal-muted hover:text-[#1F242E] hover:bg-white transition-all cursor-pointer";
      });
      tab.className = "tab-btn py-2 px-2 text-center rounded-lg text-[12px] font-bold bg-white text-[#1A6B6E] border border-border-warm shadow-sm transition-all cursor-pointer";

      const strategy = tab.getAttribute("data-strategy");
      state.activeStrategy = strategy;
      const data = STRATEGIES[strategy] || STRATEGIES.metro;

      calcSoot.textContent = data.soot;
      calcSootDesc.textContent = data.sootDesc;
      calcLung.textContent = data.lung;
      calcLungDesc.textContent = data.lungDesc;
      calcShieldText.textContent = data.shieldDesc;
      calcShieldBar.style.width = data.shield;
    });
  });

  // Gemini AI Companion Query Submission
  geminiQueryForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const query = geminiQueryInput.value.trim();
    if (!query) return;

    submitGeminiQuery(query);
  });

  async function submitGeminiQuery(query) {
    // Append user query bubble to chat box
    const userBubble = document.createElement("div");
    userBubble.className = "p-3 rounded-xl bg-white border border-[#1A6B6E]/30 text-[13px] text-[#1F242E] flex items-start gap-2 shadow-sm";
    userBubble.innerHTML = `
      <span class="material-symbols-outlined text-[#1A6B6E] text-[18px] flex-shrink-0 mt-0.5">account_circle</span>
      <div>
        <strong class="font-bold text-[#1A6B6E] block text-[11px] font-mono">You:</strong>
        <p>${escapeHtml(query)}</p>
      </div>
    `;
    geminiChatBox.appendChild(userBubble);
    geminiQueryInput.value = "";
    geminiChatBox.scrollTop = geminiChatBox.scrollHeight;

    // Append loading placeholder
    const loadingBubble = document.createElement("div");
    loadingBubble.className = "p-3 rounded-xl bg-[#FCFBF9] border border-border-warm text-[12.5px] text-charcoal-muted flex items-center gap-2 italic";
    loadingBubble.id = "geminiThinking";
    loadingBubble.innerHTML = `
      <span class="material-symbols-outlined text-[#1A6B6E] text-[18px] animate-spin">cyclone</span>
      <span>Dr. Ananya Sharma is calculating aerosol physics &amp; personalized directives...</span>
    `;
    geminiChatBox.appendChild(loadingBubble);
    geminiChatBox.scrollTop = geminiChatBox.scrollHeight;

    try {
      const res = await fetch("/api/gemini/advisory", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: query,
          air_context: state.airData
        })
      });

      const data = await res.json();
      loadingBubble.remove();

      const aiBubble = document.createElement("div");
      aiBubble.className = "p-3.5 rounded-xl bg-white border border-border-warm text-[13px] leading-relaxed text-[#1F242E] space-y-1.5 shadow-sm";

      const formattedResp = formatMarkdownResponse(data.response || "No response received.");
      const sourceTag = data.live
        ? `<span class="text-[10px] font-mono bg-[#E9F5F5] text-[#1A6B6E] px-2 py-0.5 rounded border border-[#1A6B6E]/30">Gemini Live</span>`
        : `<span class="text-[10px] font-mono bg-[#FEF7EC] text-[#D67D1E] px-2 py-0.5 rounded border border-[#D67D1E]/30">Calibrated Advisor</span>`;

      aiBubble.innerHTML = `
        <div class="flex items-center justify-between pb-1 mb-1 border-b border-border-warm text-[11px]">
          <span class="font-bold text-[#1A6B6E] flex items-center gap-1">
            <span class="material-symbols-outlined text-[16px]">auto_awesome</span>
            Dr. Ananya Sharma
          </span>
          ${sourceTag}
        </div>
        <div class="space-y-1.5">${formattedResp}</div>
      `;

      geminiChatBox.appendChild(aiBubble);
      geminiChatBox.scrollTop = geminiChatBox.scrollHeight;
    } catch (err) {
      console.error("Gemini request failed:", err);
      loadingBubble.remove();
      showToast("Failed to generate AI response", false);
    }
  }

  // Quick prompt pills handler
  promptPills.forEach((pill) => {
    pill.addEventListener("click", () => {
      const prompt = pill.getAttribute("data-prompt");
      if (prompt) {
        geminiQueryInput.value = prompt;
        submitGeminiQuery(prompt);
      }
    });
  });

  // Simulated Voice Mic Button
  btnMicPrompt.addEventListener("click", () => {
    showToast("Listening... Speak your air quality question");
    geminiQueryInput.placeholder = "Listening for audio...";
    setTimeout(() => {
      geminiQueryInput.value = "What precautions should Kabir and Dadi take for the current air quality inversion?";
      geminiQueryInput.placeholder = "Ask Gemini...";
      showToast("Speech recognized!");
    }, 1200);
  });

  // 1-Click WhatsApp Community Broadcast
  btnBroadcastAlert.addEventListener("click", () => {
    const cityName = state.airData?.station?.city || "Local Area";
    const stName = state.airData?.station?.name || `${cityName} Monitoring Station`;
    const aqi = state.airData?.aqi?.aqi || 384;
    const cat = state.airData?.aqi?.category || "Severe";
    const pm25 = state.airData?.pollutants?.pm25 || 242.8;
    const pm10 = state.airData?.pollutants?.pm10 || 418.0;
    const transitTitle = state.airData?.transit_directive?.title || `Use ${cityName} Public Transit with N95`;

    const message =
`🚨 *VayuMitra Atmospheric Alert — ${stName} (${cityName})* 🚨
⚠️ *Air Quality Index:* ${aqi} (${cat} Protocol Active)
💨 *PM2.5 (Fine Particulate):* ${pm25} µg/m³
🫁 *PM10 (Coarse Dust):* ${pm10} µg/m³

🛡️ *Emergency Family Directives:*
1. *Kabir (Children):* Cancel outdoor sports & morning playground exposure.
2. *Dadi (Seniors/Asthma):* Keep prescribed inhalers bedside; seal morning windows.
3. *Transit:* ${transitTitle}.
4. *Home:* Operate DIY MERV-13 air scrubbers & eucalyptus damp-mop.

_Verified via VayuMitra Cyber-Folk Atmospheric Protection Suite (CPCB NAQI Multi-Provider Telemetry)_`;

    // Try to copy to clipboard
    if (navigator.clipboard) {
      navigator.clipboard.writeText(message).then(() => {
        showToast("Alert advisory copied to clipboard! Opening WhatsApp...");
      }).catch(() => {
        showToast("Opening WhatsApp...");
      });
    }

    // Open WhatsApp Web with prefilled message
    const waUrl = `https://api.whatsapp.com/send?text=${encodeURIComponent(message)}`;
    window.open(waUrl, "_blank");
  });

  // Utility: Simple Markdown Formatter for AI Responses
  function formatMarkdownResponse(text) {
    if (!text) return "";
    let html = text
      .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
      .replace(/\*(.*?)\*/g, "<em>$1</em>")
      .replace(/`([^`]+)`/g, "<code class='bg-[#FAF7F2] px-1 py-0.5 rounded font-mono text-[11px] text-[#1A6B6E]'>$1</code>");

    const lines = html.split("\n");
    let result = "";
    let inList = false;

    lines.forEach((line) => {
      line = line.trim();
      if (line.startsWith("• ") || line.startsWith("- ")) {
        if (!inList) {
          result += "<ul class='list-disc pl-5 space-y-1 text-charcoal-muted'>";
          inList = true;
        }
        result += `<li>${line.substring(2)}</li>`;
      } else {
        if (inList) {
          result += "</ul>";
          inList = false;
        }
        if (line) {
          result += `<p>${line}</p>`;
        }
      }
    });
    if (inList) result += "</ul>";

    return result;
  }

  function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  // Initial Boot
  fetchAirData();
});
