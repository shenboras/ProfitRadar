(() => {
    let {revisions, precision} = JSON.parse(document.querySelector('#revision-data').textContent);
    const before = document.querySelector('#before');
    const after = document.querySelector('#after');
    const diff = (a, b) => a == null || b == null ? null : BigInt(b) - BigInt(a);

    function money(value, currency) {
        if (value == null) return '—';
        const units = BigInt(value);
        const digits = precision[currency];
        const magnitude = (units < 0n ? -units : units).toString().padStart(digits + 1, '0');
        const amount = digits ? magnitude.slice(0, -digits) + ',' + magnitude.slice(-digits) : magnitude;
        return (units < 0n ? '−' : '') + amount + ' ' + currency;
    }

    function catalog(rows) {
        const result = new Map();
        for (const row of rows) {
            const key = JSON.stringify([row.variant_id, row.currency]);
            if (!result.has(key)) result.set(key, []);
            result.get(key).push(row);
        }
        return result;
    }

    function* values(rows, boundaries) {
        let active = null;
        const starts = new Map(rows.map(row => [row.valid_from, row]));
        for (const day of boundaries) {
            if (starts.has(day)) active = starts.get(day);
            if (active?.valid_to && day >= active.valid_to) active = null;
            yield active?.unit_cost.minor_units ?? null;
        }
    }

    function costRows(left, right) {
        const old = catalog(left), next = catalog(right);
        const rows = [];
        for (const key of [...new Set([...old.keys(), ...next.keys()])].sort()) {
            const [variant, currency] = JSON.parse(key);
            const a = old.get(key) ?? [], b = next.get(key) ?? [];
            const boundaries = [...new Set([...a, ...b].flatMap(
                row => [row.valid_from, row.valid_to]
            ).filter(Boolean))].sort();
            const prior = values(a, boundaries), current = values(b, boundaries);
            boundaries.forEach((day, i) => {
                const x = prior.next().value, y = current.next().value;
                if (x !== y) rows.push([variant, day, boundaries[i + 1] ?? 'Açık',
                    money(x, currency), money(y, currency), money(diff(x, y), currency)]);
            });
        }
        return rows;
    }

    function renderTable(id, headers, rows) {
        const host = document.getElementById(id);
        if (!rows.length) {
            host.textContent = id === 'prices' ? 'Bu revizyonlarda birim maliyet farkı yok.' : 'Kayıt yok.';
            return;
        }
        const table = document.createElement('table');
        const heading = table.createTHead().insertRow();
        for (const title of headers) {
            const th = document.createElement('th');
            th.scope = 'col';
            th.textContent = title;
            heading.append(th);
        }
        const body = table.createTBody();
        for (const values of rows) {
            const row = body.insertRow();
            for (const value of values) row.insertCell().textContent = value;
        }
        host.replaceChildren(table);
    }

    function campaignRows(left, right) {
        const key = row => JSON.stringify([row.currency, row.campaign]);
        const previous = new Map(left.map(row => [key(row), row.contribution]));
        const current = new Map(right.map(row => [key(row), row.contribution]));
        const keys = [...new Set([...previous.keys(), ...current.keys()])].sort();
        return keys.map(id => {
            const [currency, campaign] = JSON.parse(id);
            const a = previous.get(id) ?? '0';
            const b = current.get(id) ?? '0';
            return {delta: diff(a, b), cells: [
                currency, campaign ? campaign[0] + ' / ' + campaign[1] : 'Eşleştirilmemiş',
                money(a, currency), money(b, currency), money(diff(a, b), currency)
            ]};
        }).sort((a, b) => Number(b.delta !== 0n) - Number(a.delta !== 0n)).map(row => row.cells);
    }

    function formatPercent(value) {
        const bps = BigInt(value);
        return (bps / 100n).toString() + ',' + (bps % 100n).toString().padStart(2, '0') + '%';
    }

    const simulator = document.querySelector('#margin-simulator');
    const editor = document.querySelector('#bulk-editor');
    let draft = null;
    let pricedInputs = null;
    let priceRequest = 0;

    function resetPriceEditor() {
        if (!editor) return;
        priceRequest++;
        draft = pricedInputs = null;
        updateBatchButtons();
        editor.hidden = true;
        editor.querySelector('#price-draft').replaceChildren();
        editor.querySelector('#price-confirm').hidden = true;
        editor.querySelector('#confirm-local-price').checked = false;
        editor.querySelector('#price-status').textContent = '';
    }

    if (editor) {
        const status = editor.querySelector('#price-status');
        const confirmation = editor.querySelector('#confirm-local-price');
        const controls = editor.querySelector('#price-confirm');
        const apply = editor.querySelector('#price-apply');
        const previewButton = editor.querySelector('#price-preview');
        const setDisabled = () => { apply.disabled = !confirmation.checked || !draft; };
        confirmation.addEventListener('change', setDisabled);

        async function postPrice(path, payload) {
            const response = await fetch(path, {method: 'POST',
                headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
            if (!response.ok) throw new Error(await response.text());
            return response.json();
        }

        previewButton.addEventListener('click', async () => {
            if (!pricedInputs) return;
            const request = ++priceRequest;
            previewButton.disabled = true;
            draft = null;
            controls.hidden = true;
            confirmation.checked = false;
            editor.querySelector('#price-draft').replaceChildren();
            status.textContent = 'Öneri hazırlanıyor…';
            try {
                const proposal = await postPrice('price-preview', pricedInputs);
                if (request !== priceRequest) return;
                draft = proposal;
                const scenario = proposal.scenario;
                const currency = scenario.currency;
                const current = proposal.current_price;
                const proposed = proposal.proposed_price;
                status.textContent = scenario.variant_id + ' · Maliyet tarihi ' + proposal.effective_on +
                    ' · Son onay zamanı (UTC) ' + proposal.expires_at.slice(0, 19).replace('T', ' ') +
                    (proposal.shopify ? ' · Shopify varyantı ' + proposal.shopify.variant_gid +
                        '. Onay, test mağazasındaki fiyatı hemen günceller.' :
                        '. Onay, yerel fiyatı hemen değiştirir.');
                const active = proposal.competitors.filter(row => !row.stale);
                const market = active.length
                    ? active.reduce((a, b) => BigInt(a.price) < BigInt(b.price) ? a : b)
                    : null;
                renderTable('price-draft', ['Mevcut fiyat', 'Önerilen fiyat', 'Değişim',
                    'Başabaş', 'En düşük güncel rakip', 'Öneri − rakip'], [[
                    money(current, currency), money(proposed, currency), money(diff(current, proposed), currency),
                    money(scenario.break_even.price, currency),
                    market ? market.competitor + ' · ' + money(market.price, currency) : '—',
                    market ? money(diff(market.price, proposed), currency) : '—'
                ]]);
                controls.hidden = false;
                setDisabled();
            } catch (error) {
                if (request === priceRequest) status.textContent = error.message;
            } finally {
                previewButton.disabled = false;
            }
        });

        apply.addEventListener('click', async () => {
            if (!draft || !confirmation.checked || apply.disabled) return;
            const request = priceRequest;
            apply.disabled = true;
            confirmation.disabled = true;
            previewButton.disabled = true;
            try {
                const result = await postPrice('price-apply', {proposal_id: draft.proposal_id,
                    proposed_price: draft.proposed_price, confirmed: true});
                if (request !== priceRequest) return;
                if (result.state === 'pending') {
                    status.textContent = 'Shopify sonucu henüz doğrulanamadı. Aynı onay yalnızca fiyatı yeniden okur.';
                    return;
                }
                status.textContent = result.state === 'verified'
                    ? 'Shopify test mağazası fiyatı doğrulandı · ' + result.shop
                    : 'Yerel fiyat uygulandı · Katalog sürümü ' + result.version;
                if (priceHistory) refreshShopifyHistory();
                controls.hidden = true;
                draft = null;
            } catch (error) {
                if (request === priceRequest) status.textContent = error.message;
            } finally {
                confirmation.disabled = false;
                previewButton.disabled = false;
                setDisabled();
            }
        });
    }

    const priceHistory = document.querySelector('#shopify-history');
    let refreshShopifyHistory = () => {};
    if (priceHistory) {
        let restore = null;
        let working = false;
        const status = priceHistory.querySelector('#history-status');
        const panel = priceHistory.querySelector('#restore-draft');
        const checkbox = priceHistory.querySelector('#restore-confirm');
        const apply = priceHistory.querySelector('#restore-apply');
        const setDisabled = () => { apply.disabled = working || !restore || !checkbox.checked; };
        checkbox.addEventListener('change', setDisabled);

        async function requestHistory(path, payload) {
            const options = payload ? {method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(payload)} : {cache: 'no-store'};
            const response = await fetch(path, options);
            if (!response.ok) throw new Error(await response.text());
            return response.json();
        }

        function reportError(error) {
            status.textContent = error.message;
        }

        async function refreshPriceHistory() {
            const {history} = await requestHistory('price-history');
            if (!history.length) {
                priceHistory.querySelector('#history-rows').textContent = 'Bu zincirde Shopify fiyat işlemi yok.';
                return;
            }
            renderTable('history-rows', ['Varyant', 'Önceki fiyat', 'Gönderilen fiyat', 'Onaylayan',
                'Onay zamanı (UTC)', 'Durum', 'İşlem'], history.map(row => [
                row.variant_id, money(row.old_price, row.currency), money(row.new_price, row.currency),
                row.actor, row.confirmed_at.slice(0, 19).replace('T', ' '),
                row.verified_at ? (row.undo_of ? 'Geri alma doğrulandı' : 'Doğrulandı') : 'Doğrulama bekliyor', ''
            ]));
            priceHistory.querySelectorAll('#history-rows tbody tr').forEach((element, i) => {
                const row = history[i];
                if (!row.can_restore) return;
                const button = document.createElement('button');
                button.type = 'button';
                button.textContent = 'Geri almayı önizle';
                button.addEventListener('click', async () => {
                    if (working) return;
                    panel.hidden = true;
                    checkbox.checked = false;
                    restore = null;
                    working = true;
                    try {
                        restore = await requestHistory('price-restore', {original_id: row.proposal_id});
                        const code = restore.scenario.currency;
                        priceHistory.querySelector('#restore-details').textContent =
                            restore.shopify.shop + ' · ' + restore.shopify.variant_gid + ' · ' +
                            money(restore.current_price, code) + ' → ' + money(restore.proposed_price, code);
                        status.textContent = 'Onay verirseniz fiyat test mağazasında hemen değiştirilir.';
                        panel.hidden = false;
                    } catch (error) {
                        reportError(error);
                    } finally {
                        working = false;
                        setDisabled();
                    }
                });
                element.lastElementChild.append(button);
            });
        }

        apply.addEventListener('click', async () => {
            if (apply.disabled) return;
            working = true;
            setDisabled();
            try {
                const result = await requestHistory('price-apply', {proposal_id: restore.proposal_id,
                    proposed_price: restore.proposed_price, confirmed: true});
                if (result.state === 'verified') {
                    status.textContent = 'Shopify eski fiyatı doğrulandı.';
                    panel.hidden = true;
                    restore = null;
                } else {
                    status.textContent = 'Sonuç doğrulanmadı. Aynı onay tekrar yazmadan yalnızca fiyatı kontrol eder.';
                }
                await refreshPriceHistory();
            } catch (error) {
                reportError(error);
            } finally {
                working = false;
                setDisabled();
            }
        });
        priceHistory.querySelector('#load-price-history').addEventListener('click',
            () => refreshPriceHistory().catch(reportError));
        refreshPriceHistory().catch(reportError);
        refreshShopifyHistory = () => refreshPriceHistory().catch(reportError);
    }

    const batchPanel = document.querySelector('#shopify-batch');
    let updateBatchButtons = () => {};
    if (batchPanel) {
        const queue = new Map();
        const add = batchPanel.querySelector('#queue-price-scenario');
        const clear = batchPanel.querySelector('#reset-price-queue');
        const preview = batchPanel.querySelector('#preview-price-batch');
        const approval = batchPanel.querySelector('#batch-approval');
        const apply = batchPanel.querySelector('#apply-price-batch');
        const confirm = batchPanel.querySelector('#batch-confirm');
        const status = batchPanel.querySelector('#batch-status');
        let batch = null;
        let busy = false;
        const stateText = {verified: 'Doğrulandı', rejected: 'Reddedildi', pending: 'Doğrulama bekliyor',
            not_attempted: 'Gönderilmedi'};
        updateBatchButtons = () => {
            add.disabled = busy || !pricedInputs ||
                (queue.size >= 10 && !queue.has(pricedInputs.variant_id));
            clear.disabled = busy;
            preview.disabled = busy || queue.size < 2;
            apply.disabled = busy || !batch || !approval.checked;
        };

        function updateQueue() {
            batch = null;
            approval.checked = false;
            confirm.hidden = true;
            batchPanel.querySelector('#batch-preview').replaceChildren();
            batchPanel.querySelector('#batch-results').replaceChildren();
            batchPanel.querySelector('#batch-size').textContent = queue.size + ' SKU seçildi' +
                (queue.size ? ' · ' + [...queue.keys()].join(', ') : '.');
            status.textContent = '';
            updateBatchButtons();
        }

        async function postBatch(path, payload) {
            const response = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(payload)});
            if (!response.ok) throw new Error(await response.text());
            return response.json();
        }

        add.addEventListener('click', () => {
            if (!pricedInputs) return;
            if (queue.size && queue.values().next().value.revision !== pricedInputs.revision) {
                status.textContent = 'SKU’ları aynı rapor revizyonundan seçin.';
                return;
            }
            queue.set(pricedInputs.variant_id, pricedInputs);
            updateQueue();
        });
        clear.addEventListener('click', () => { queue.clear(); updateQueue(); });
        approval.addEventListener('change', updateBatchButtons);
        function showBatchPreview(draft, restoring = false) {
            batch = draft;
            approval.checked = false;
            renderTable('batch-preview', ['SKU', 'Varyant GID', 'Mevcut', 'Önerilen'], batch.items.map(row => [
                row.scenario.variant_id, row.shopify.variant_gid, money(row.current_price, row.scenario.currency),
                money(row.proposed_price, row.scenario.currency)
            ]));
            status.textContent = batch.items[0].shopify.shop + (restoring
                ? ' · Yalnız gönderilmemiş SKU’lar. Yeni açık onay gerekir.'
                : ' · Tek onay, listelenen tüm SKU’lar.');
            confirm.hidden = false;
        }

        async function refreshRecovery() {
            const holder = batchPanel.querySelector('#batch-recovery');
            const feedback = batchPanel.querySelector('#batch-recovery-status');
            try {
                const response = await fetch('price-batch-recoverable', {cache: 'no-store'});
                if (!response.ok) throw new Error(await response.text());
                const {batches} = await response.json();
                holder.replaceChildren();
                feedback.textContent = batches.length ? '' : 'Devam edilecek işlem yok.';
                for (const row of batches) {
                    const entry = document.createElement('p');
                    const context = document.createElement('span');
                    context.textContent = row.confirmed_at.slice(0, 19).replace('T', ' ') +
                        ' UTC · Gönderilmedi: ' + row.pending.join(', ') + ' ';
                    const button = document.createElement('button');
                    button.type = 'button';
                    button.textContent = row.state === 'running'
                        ? 'İşlemi durdur ve kalanları önizle' : 'Gönderilmeyenleri önizle';
                    button.addEventListener('click', async () => {
                        if (busy) return;
                        updateQueue();
                        busy = true;
                        updateBatchButtons();
                        button.disabled = true;
                        try {
                            showBatchPreview(await postBatch('price-batch-resume', {batch_id: row.batch_id}), true);
                        } catch (error) { status.textContent = error.message; }
                        finally { button.disabled = false; busy = false; updateBatchButtons(); }
                    });
                    entry.append(context, button);
                    holder.append(entry);
                }
            } catch (error) { feedback.textContent = error.message; }
        }

        async function refreshBatchHistory() {
            const feedback = batchPanel.querySelector('#batch-history-status');
            try {
                const response = await fetch('price-batch-history', {cache: 'no-store'});
                if (!response.ok) throw new Error(await response.text());
                const {batches} = await response.json();
                const batchStates = {completed: 'Tamamlandı', running: 'Devam ediyor',
                    stopped: 'Durdu', rejected: 'Ön kontrolde durdu'};
                renderTable('batch-history-rows',
                    ['Onay (UTC)', 'İşlem', 'Durum', 'SKU', 'Önceki fiyat', 'Onaylanan fiyat', 'SKU sonucu'],
                    batches.flatMap(batch => batch.items.map(item => [
                        batch.confirmed_at.slice(0, 19).replace('T', ' '),
                        batch.parent_batch_id ? 'Devam · ' + batch.batch_id.slice(0, 8) +
                            ' (' + batch.parent_batch_id.slice(0, 8) + ')' : batch.batch_id.slice(0, 8),
                        batchStates[batch.state], item.variant_id, money(item.current_price, item.currency),
                        money(item.proposed_price, item.currency), stateText[item.state]
                    ])));
                feedback.textContent = '';
            } catch (error) {
                batchPanel.querySelector('#batch-history-rows').replaceChildren();
                feedback.textContent = error.message;
            }
        }

        batchPanel.querySelector('#refresh-batch-recovery').addEventListener('click', refreshRecovery);
        batchPanel.querySelector('#refresh-batch-history').addEventListener('click', refreshBatchHistory);
        refreshRecovery();
        refreshBatchHistory();
        preview.addEventListener('click', async () => {
            updateQueue();
            busy = true;
            updateBatchButtons();
            status.textContent = 'Shopify fiyatları okunuyor…';
            try {
                showBatchPreview(await postBatch('price-batch-preview', {scenarios: [...queue.values()]}));
            } catch (error) { status.textContent = error.message; }
            finally { busy = false; updateBatchButtons(); }
        });
        apply.addEventListener('click', async () => {
            if (apply.disabled) return;
            busy = true;
            updateBatchButtons();
            try {
                const outcome = await postBatch('price-batch-apply', {batch_id: batch.batch_id, confirmed: true});
                renderTable('batch-results', ['SKU', 'Sonuç', 'Ayrıntı'], outcome.items.map(row => [
                    row.variant_id, stateText[row.state], row.message ?? ''
                ]));
                status.textContent = {completed: 'Tüm fiyatlar doğrulandı.', rejected: 'Ön kontrol başarısız. Fiyat gönderilmedi.',
                    stopped: 'Toplu işlem durdu. Gönderilmeyen satırları kontrol edin.',
                    running: 'İşlem başladı. Aynı onay yeni yazım göndermez.',
                    superseded: 'Bu önizleme yenilenmiş. Güncel önizlemeyi açın.'}[outcome.state];
                if (outcome.state !== 'running') confirm.hidden = true;
                refreshShopifyHistory();
                refreshRecovery();
                refreshBatchHistory();
            } catch (error) { status.textContent = error.message; }
            finally { busy = false; updateBatchButtons(); }
        });
    }

    let scenarioRequest = 0;
    let scenarioRevision;
    function updateSimulator(snapshot) {
        if (!simulator || scenarioRevision === after.value) return;
        scenarioRevision = after.value;
        resetPriceEditor();
        scenarioRequest++;
        const approved = snapshot.costs.filter(row => row.approval_ref);
        const select = simulator.elements.sku;
        const selected = select.value;
        const variants = new Map(approved.map(row => [
            JSON.stringify([row.variant_id, row.currency]), row
        ]));
        select.replaceChildren(...Array.from(variants, ([key, row]) =>
            new Option(row.variant_id + ' · ' + row.currency, key)));
        if (variants.has(selected)) select.value = selected;
        simulator.querySelector('button').disabled = !approved.length;
        simulator.elements.effective_on.value = variants.get(select.value)?.valid_from ?? '';
        document.querySelector('#margin-results').replaceChildren();
        document.querySelector('#price-spy').hidden = true;
        document.querySelector('#margin-status').textContent =
            approved.length ? '' : 'Bu revizyonda onaylı SKU maliyeti yok.';
    }

    if (simulator) {
        simulator.addEventListener('input', () => {
            resetPriceEditor();
            scenarioRequest++;
            document.querySelector('#margin-results').replaceChildren();
        document.querySelector('#price-spy').hidden = true;
            document.querySelector('#margin-status').textContent = '';
        });
        simulator.elements.sku.addEventListener('change', () => {
            const [variant, currency] = JSON.parse(simulator.elements.sku.value);
            const versions = revisions[after.value].costs.filter(row =>
                row.approval_ref && row.variant_id === variant && row.currency === currency);
            simulator.elements.effective_on.value = versions.map(row => row.valid_from).sort().at(-1);
        });
        simulator.addEventListener('submit', async event => {
            event.preventDefault();
            resetPriceEditor();
            const request = ++scenarioRequest;
            const status = document.querySelector('#margin-status');
            const {sku, ...fields} = Object.fromEntries(new FormData(simulator));
            const [variant_id, currency] = JSON.parse(sku);
            status.textContent = 'Hesaplanıyor…';
            document.querySelector('#margin-results').replaceChildren();
        document.querySelector('#price-spy').hidden = true;
            try {
                const inputs = {...fields, variant_id, currency, revision: Number(after.value)};
                const response = await fetch('simulate', {
                    method: 'POST', headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(inputs)
                });
                if (!response.ok) throw new Error(await response.text());
                const result = await response.json();
                if (request !== scenarioRequest) return;
                status.textContent = 'Revizyon ' + result.revision + ' · Onaylı birim maliyet ' +
                    money(result.unit_cost, currency);
                renderTable('margin-results', ['Senaryo', 'Asgari fiyat', 'Toplam komisyon', 'Katkı',
                    'Katkı oranı'], [['Başabaş', result.break_even], ['Hedef oran', result.target]]
                    .map(([label, row]) => [label, money(row.price, currency), money(row.fees, currency),
                        money(row.contribution, currency), formatPercent(row.achieved_bps)]));
                if (editor) {
                    pricedInputs = inputs;
                    updateBatchButtons();
                    editor.hidden = false;
                }
                const prices = result.competitor_prices;
                document.querySelector('#price-spy').hidden = false;
                if (!prices.length) {
                    document.querySelector('#competitor-prices').textContent =
                        'Bu SKU, para birimi ve tarih için izinli fiyat gözlemi yok.';
                } else {
                    renderTable('competitor-prices', ['Rakip', 'Kaynak', 'Gözlem (UTC)', 'Fiyat',
                        'Başabaş farkı', 'Hedef fiyat farkı'], prices.map(row => [
                        row.competitor, row.source_id + ' / ' + row.source_ref,
                        row.observed_at.slice(0, 16).replace('T', ' ') + (row.stale ? ' · Eski' : ''),
                        money(row.price, currency), money(row.versus_break_even, currency),
                        money(row.versus_target, currency)
                    ]));
                }
            } catch (error) {
                if (request === scenarioRequest) status.textContent = error.message;
            }
        });
    }

    function refresh() {
        const left = revisions[before.value], right = revisions[after.value];
        updateSimulator(right);
        const currencies = [...new Set([...Object.keys(left.totals), ...Object.keys(right.totals)])].sort();
        renderTable('contributions', ['Para birimi', 'Önce', 'Sonra', 'Fark'], currencies.map(code => {
            const a = left.totals[code], b = right.totals[code];
            return [code, money(a, code), money(b, code), money(diff(a, b), code)];
        }));
        renderTable('adprofit', ['Para birimi', 'Kanal / Kampanya', 'Önce', 'Sonra', 'Fark'],
            campaignRows(left.campaigns, right.campaigns));
        renderTable('prices', ['Varyant', 'Başlangıç', 'Bitiş hariç', 'Önce', 'Sonra', 'Fark'],
            costRows(left.costs, right.costs));
        document.querySelector('#comparison').textContent =
            'Revizyon ' + before.value + ' → ' + after.value + ' · Fark = sonra − önce';
    }

    before.addEventListener('change', refresh);
    after.addEventListener('change', refresh);
    refresh();

    if (document.querySelector('.selectors').dataset.live === 'true') {
        const status = document.querySelector('#live-status');
        const interval = 3000;
        async function poll() {
            try {
                const response = await fetch('data', {cache: 'no-store'});
                if (response.status === 403 || response.status === 404) {
                    document.querySelector('main').textContent = 'Rapor erişimi artık kullanılamıyor.';
                    return;
                }
                if (!response.ok) throw new Error('reload');
                const data = await response.json();
                const keys = Object.keys(data.revisions);
                if (keys.join(',') !== Object.keys(revisions).join(',')) {
                    for (const select of [before, after]) {
                        const selected = select.value;
                        select.replaceChildren(...keys.map(key => new Option('Revizyon ' + key, key)));
                        if (keys.includes(selected)) select.value = selected;
                    }
                    revisions = data.revisions;
                    precision = data.precision;
                    renderTable('archive', ['Revizyon', 'Kayıt', 'Onay', 'Motor'], keys.map(key => {
                        const record = revisions[key];
                        return [key, record.batch_id, record.approval ?? 'İlk kayıt', record.engine_version];
                    }));
                    refresh();
                }
                status.textContent = 'Canlı bağlantı · ' + keys.length + ' revizyon';
            } catch {
                status.textContent = 'Bağlantı kesildi. Ekrandaki veriler son başarılı okumaya ait.';
            }
            window.setTimeout(poll, interval);
        }
        poll();
    }
})();

(() => {
    const container = document.querySelector('#offers');
    if (!container) return;
    const status = document.querySelector('#offer-status');
    let fingerprint;
    let busy = false;

    async function approve(offer, date, button) {
        if (busy || !date.reportValidity()) return;
        busy = true;
        button.disabled = true;
        try {
            const response = await fetch('approve', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({event_id: offer.event_id, variant_id: offer.variant_id,
                    new_cost: offer.new_cost, valid_from: date.value})
            });
            if (!response.ok) throw new Error(await response.text());
            const {revision} = await response.json();
            status.textContent = 'Onay kaydedildi · Revizyon ' + revision;
            button.closest('article').remove();
        } catch (error) {
            status.textContent = error.message;
            button.disabled = false;
        } finally {
            busy = false;
        }
    }

    function show(offers, today) {
        if (!offers.length) {
            container.textContent = 'Uygulanacak teklif yok.';
            return;
        }
        container.replaceChildren(...offers.map(offer => {
            const card = document.createElement('article');
            const title = document.createElement('h3');
            title.textContent = offer.supplier_id + ' / ' + offer.supplier_sku + ' → ' + offer.variant_id;
            const prices = document.createElement('p');
            const code = offer.currency;
            const {precision} = JSON.parse(document.querySelector('#revision-data').textContent);
            function cost(amount) {
                const digits = precision[code];
                const value = amount.minor_units.padStart(digits + 1, '0');
                return (digits ? value.slice(0, -digits) + ',' + value.slice(-digits) : value) + ' ' + code;
            }
            prices.textContent = cost(offer.previous_cost) + ' → ' + cost(offer.new_cost) +
                ' · Kaynak ' + offer.source_ref;
            const label = document.createElement('label');
            label.textContent = 'Yürürlük tarihi ';
            const date = document.createElement('input');
            date.type = 'date';
            date.required = true;
            date.min = today > offer.observed_on ? today : offer.observed_on;
            date.value = offer.valid_from ?? date.min;
            date.readOnly = offer.status === 'approved';
            label.append(date);
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = offer.status === 'approved' ? 'Onaylı teklifi uygula' : 'Onayla ve revizyon oluştur';
            button.addEventListener('click', () => approve(offer, date, button));
            card.append(title, prices, label, button);
            return card;
        }));
    }

    async function pollOffers() {
        try {
            if (!busy) {
                const response = await fetch('offers', {cache: 'no-store'});
                if (!response.ok) throw new Error(await response.text());
                const data = await response.json();
                const next = JSON.stringify(data);
                if (!busy && next !== fingerprint) {
                    fingerprint = next;
                    show(data.offers, data.today);
                }
            }
        } catch (error) {
            status.textContent = error.message;
        }
        window.setTimeout(pollOffers, 3000);
    }
    const issues = document.querySelector('#mapping-issues');
    const mappingList = document.querySelector('#mappings');
    const mappingStatus = document.querySelector('#mapping-status');
    const labels = {
        missing_mapping: 'Eksik eşleme',
        ambiguous_mapping: 'Belirsiz eşleme',
        variant_mapping_mismatch: 'Varyant uyuşmazlığı'
    };

    async function saveMapping(row, variant, button, notice, done) {
        button.disabled = true;
        try {
            const response = await fetch('mapping', {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({supplier_id: row.supplier_id, supplier_sku: row.supplier_sku,
                    candidates: row.candidates, variant_id: variant})
            });
            if (!response.ok) throw new Error(await response.text());
            notice.textContent = variant === null ? 'Eşleme silindi.' : 'Eşleme kaydedildi.';
            done();
        } catch (error) {
            notice.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    }

    function mappingCard(row, issue = false) {
        const card = document.createElement('article');
        const info = document.createElement('p');
        info.textContent = row.supplier_id + ' / ' + row.supplier_sku + ' · Kayıtlı adaylar: ' +
            (row.candidates.join(', ') || 'yok');
        card.append(info);
        if (issue) {
            const reason = document.createElement('p');
            reason.textContent = labels[row.reason] + ' · CSV satırı ' + row.line +
                ' · Rapordaki varyant: ' + row.reported_variant;
            card.append(reason);
        }
        const label = document.createElement('label');
        label.textContent = 'Varyant kimliği ';
        const field = document.createElement('input');
        field.required = true;
        field.maxLength = 256;
        field.value = issue ? row.reported_variant : row.candidates.length === 1 ? row.candidates[0] : '';
        label.append(field);
        const save = document.createElement('button');
        save.type = 'button';
        save.textContent = 'Eşlemeyi kaydet';
        const notice = document.createElement('p');
        notice.setAttribute('role', 'status');
        save.addEventListener('click', () => {
            if (!field.reportValidity()) return;
            const variant = field.value.trim();
            saveMapping(row, variant, save, notice, () => {
                row.candidates = [variant];
                if (issue) {
                    notice.textContent = 'Eşleme kaydedildi. Aynı CSV’yi yeniden içe aktarabilirsiniz.';
                }
                refreshMappings();
            });
        });
        card.append(label, save, notice);
        if (!issue) {
            const remove = document.createElement('button');
            remove.type = 'button';
            remove.textContent = 'Eşlemeyi sil';
            remove.addEventListener('click', () => {
                if (window.confirm('Bu tedarikçi SKU’sunun eşlemesi silinsin mi?')) {
                    saveMapping(row, null, remove, mappingStatus, refreshMappings);
                }
            });
            card.append(remove);
        }
        return card;
    }

    async function refreshMappings() {
        try {
            const response = await fetch('mappings', {cache: 'no-store'});
            if (!response.ok) throw new Error(await response.text());
            const data = await response.json();
            mappingList.replaceChildren(...data.mappings.map(row => mappingCard(row)));
            if (!data.mappings.length) mappingList.textContent = 'Kayıtlı eşleme yok.';
        } catch (error) {
            mappingStatus.textContent = error.message;
        }
    }

    document.querySelector('#refresh-mappings').addEventListener('click', refreshMappings);
    document.querySelector('#new-mapping').addEventListener('submit', event => {
        event.preventDefault();
        const form = event.currentTarget;
        const {supplier, sku, variant} = form.elements;
        saveMapping({supplier_id: supplier.value.trim(), supplier_sku: sku.value.trim(), candidates: []},
            variant.value.trim(), event.submitter, mappingStatus, () => {
                form.reset();
                refreshMappings();
            });
    });

    const form = document.querySelector('#supplier-import');
    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (busy) return;
        const file = form.elements.report.files[0];
        if (!file) return;
        busy = true;
        const button = form.querySelector('button');
        button.disabled = true;
        try {
            const response = await fetch('import', {
                method: 'POST',
                headers: {'Content-Type': 'text/csv', 'X-Observed-On': form.elements.observed_on.value},
                body: file
            });
            if (response.status === 409 && response.headers.get('Content-Type').includes('application/json')) {
                const {issues: blocked} = await response.json();
                issues.replaceChildren(...blocked.map(row => mappingCard(row, true)));
                status.textContent = 'CSV kaydedilmedi. Eşlemeleri düzelterek aynı dosyayı yeniden aktarın.';
                return;
            }
            if (!response.ok) throw new Error(await response.text());
            const result = await response.json();
            issues.replaceChildren();
            status.textContent = result.created + ' yeni teklif · ' + result.repeated +
                ' tekrar · ' + result.unchanged + ' değişmeyen maliyet';
            form.elements.report.value = '';
        } catch (error) {
            status.textContent = error.message;
        } finally {
            busy = false;
            button.disabled = false;
        }
    });
    pollOffers();
})();
