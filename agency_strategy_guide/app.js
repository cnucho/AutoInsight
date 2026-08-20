(function () {
  const data = window.AGENCY_STRATEGY_GUIDE_DATA;
  const byId = (rows, key) => Object.fromEntries(rows.map((row) => [row[key], row]));
  const modelById = byId(data.models, "model_id");
  const counts = data.sourceCounts || {};

  const state = {
    actorId: "parents_30s_children",
    modelId: "hyundai_santafe",
  };

  const els = {
    sourceMeters: document.getElementById("sourceMeters"),
    actorSelect: document.getElementById("actorSelect"),
    modelSelect: document.getElementById("modelSelect"),
    actorTitle: document.getElementById("actorTitle"),
    modelTitle: document.getElementById("modelTitle"),
    actorRankings: document.getElementById("actorRankings"),
    modelRankings: document.getElementById("modelRankings"),
    actorDictionary: document.getElementById("actorDictionary"),
    behaviorDictionary: document.getElementById("behaviorDictionary"),
    autoDictionary: document.getElementById("autoDictionary"),
  };

  const behaviorViews = [
    { id: "intent", label: "사고 싶은 차", behavior: "구매 의향" },
    { id: "purchased", label: "산 차", behavior: "구매" },
    { id: "owned", label: "보유 차", behavior: "보유" },
  ];

  const actorCells = [
    {
      id: "male_40_plus",
      label: "40대 이상 남성",
      attributes: ["연령대", "성별", "예산대", "교체 단계"],
      common: [
        { field: "body_type", values: ["suv", "sedan"], weight: 1 },
        { field: "price_band", values: ["upper_mainstream", "upper_mainstream_family", "premium_upper_mid"], weight: 1 },
      ],
      rules: {
        intent: [{ ids: ["hyundai_santafe", "hyundai_palisade", "hyundai_grandeur"], weight: 3 }],
        purchased: [{ ids: ["hyundai_grandeur", "hyundai_santafe", "kia_sorento"], weight: 3 }],
        owned: [{ ids: ["hyundai_sonata", "hyundai_grandeur", "hyundai_santafe"], weight: 3 }],
      },
    },
    {
      id: "parents_30s_children",
      label: "30대 자녀 가구",
      attributes: ["연령대", "자녀 여부", "좌석 필요", "안전 중시"],
      common: [
        { field: "family_use_flag", values: ["1"], weight: 2 },
        { field: "body_type", values: ["suv", "mpv"], weight: 1 },
      ],
      rules: {
        intent: [{ ids: ["hyundai_santafe", "kia_sorento", "kia_carnival"], weight: 3 }],
        purchased: [{ ids: ["hyundai_tucson", "kia_sportage", "hyundai_santafe"], weight: 3 }],
        owned: [{ ids: ["hyundai_tucson", "kia_sportage", "kia_seltos"], weight: 3 }],
      },
    },
    {
      id: "ev_ready_commuter",
      label: "EV 충전 가능자",
      attributes: ["충전 가능성", "기술 선호", "유지비 민감도"],
      common: [
        { field: "ev_flag", values: ["1"], weight: 2 },
        { field: "adas_level", values: ["high"], weight: 1 },
      ],
      rules: {
        intent: [{ ids: ["hyundai_ioniq5", "kia_ev6", "tesla_modely"], weight: 3 }],
        purchased: [{ ids: ["hyundai_ioniq5", "tesla_model3", "kia_ev6"], weight: 3 }],
        owned: [{ ids: ["hyundai_kona", "hyundai_ioniq5", "tesla_model3"], weight: 3 }],
      },
    },
    {
      id: "premium_import",
      label: "수입 프리미엄 관심층",
      attributes: ["브랜드 원산지", "예산대", "서비스 중시"],
      common: [
        { field: "domestic_import_flag", values: ["import"], weight: 2 },
        { field: "premium_flag", values: ["1"], weight: 2 },
      ],
      rules: {
        intent: [{ ids: ["bmw_5_series", "mercedes_e_class", "tesla_modely"], weight: 3 }],
        purchased: [{ ids: ["bmw_5_series", "mercedes_e_class", "tesla_model3"], weight: 3 }],
        owned: [{ ids: ["bmw_3_series", "mercedes_c_class", "lexus_es"], weight: 3 }],
      },
    },
  ];

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function clear(node) {
    node.textContent = "";
  }

  function option(select, value, label) {
    const node = document.createElement("option");
    node.value = value;
    node.textContent = label;
    select.appendChild(node);
  }

  function selectedActor() {
    return actorCells.find((cell) => cell.id === state.actorId) || actorCells[0];
  }

  function selectedModel() {
    return modelById[state.modelId] || data.models[0];
  }

  function modelName(model) {
    return model?.model_name || model?.model_id || "-";
  }

  function matches(model, rule) {
    if (rule.ids) return rule.ids.includes(model.model_id);
    const value = String(model[rule.field] || "").toLowerCase();
    return (rule.values || []).map(String).map((item) => item.toLowerCase()).includes(value);
  }

  function scoreModel(cell, model, view) {
    let score = 0;
    [...cell.common, ...(cell.rules[view.id] || [])].forEach((rule) => {
      if (matches(model, rule)) score += rule.weight;
    });
    return score;
  }

  function topModels(cell, view) {
    return data.models
      .map((model) => ({ model, score: scoreModel(cell, model, view) }))
      .filter((item) => item.score > 0)
      .sort((a, b) => b.score - a.score || modelName(a.model).localeCompare(modelName(b.model)))
      .slice(0, 3);
  }

  function topActors(model) {
    return actorCells
      .map((cell) => {
        const best = behaviorViews
          .map((view) => ({ cell, view, score: scoreModel(cell, model, view) }))
          .sort((a, b) => b.score - a.score)[0];
        return best;
      })
      .filter((item) => item.score > 0)
      .sort((a, b) => b.score - a.score || a.cell.label.localeCompare(b.cell.label))
      .slice(0, 3);
  }

  function renderSourceMeters() {
    clear(els.sourceMeters);
    [
      ["행위자 속성", counts.actorAttributes],
      ["행위 개념", counts.behaviorConcepts],
      ["자동차 속성", counts.automobileAttributes],
    ].forEach(([label, value]) => {
      const node = el("div", "source-meter", "");
      node.appendChild(el("span", "", label));
      node.appendChild(el("strong", "", String(value || 0)));
      els.sourceMeters.appendChild(node);
    });
  }

  function renderControls() {
    clear(els.actorSelect);
    actorCells.forEach((cell) => option(els.actorSelect, cell.id, cell.label));
    els.actorSelect.value = state.actorId;

    clear(els.modelSelect);
    data.models.forEach((model) => option(els.modelSelect, model.model_id, modelName(model)));
    els.modelSelect.value = state.modelId;
  }

  function renderActorRankings() {
    const cell = selectedActor();
    els.actorTitle.textContent = cell.label;
    clear(els.actorRankings);

    behaviorViews.forEach((view) => {
      const column = el("section", "ranking-column", "");
      column.appendChild(el("h4", "", view.label));
      const list = el("ol", "rank-list", "");
      topModels(cell, view).forEach((item) => {
        const li = el("li", "", "");
        li.appendChild(el("strong", "", modelName(item.model)));
        list.appendChild(li);
      });
      column.appendChild(list);
      els.actorRankings.appendChild(column);
    });
  }

  function renderModelRankings() {
    const model = selectedModel();
    els.modelTitle.textContent = modelName(model);
    clear(els.modelRankings);

    const list = el("ol", "rank-list reverse", "");
    topActors(model).forEach((item) => {
      const li = el("li", "", "");
      li.appendChild(el("strong", "", item.cell.label));
      li.appendChild(el("span", "", item.view.label));
      list.appendChild(li);
    });
    els.modelRankings.appendChild(list);
  }

  function renderDictionaryLine() {
    const cell = selectedActor();
    const model = selectedModel();
    els.actorDictionary.textContent = `${cell.attributes.slice(0, 3).join(" + ")} -> ${cell.label}`;
    els.behaviorDictionary.textContent = `${behaviorViews.map((view) => view.behavior).join(" / ")} -> 3개 결과열`;
    els.autoDictionary.textContent = [
      model.body_type && "차체",
      model.price_band && "가격대",
      model.family_use_flag === "1" && "가족차",
      model.ev_flag === "1" && "EV",
    ]
      .filter(Boolean)
      .join(" + ") + ` -> ${modelName(model)}`;
  }

  function render() {
    renderActorRankings();
    renderModelRankings();
    renderDictionaryLine();
  }

  els.actorSelect.addEventListener("change", (event) => {
    state.actorId = event.target.value;
    render();
  });

  els.modelSelect.addEventListener("change", (event) => {
    state.modelId = event.target.value;
    render();
  });

  renderSourceMeters();
  renderControls();
  render();
})();
