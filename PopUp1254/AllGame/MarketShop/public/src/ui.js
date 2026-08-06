'use strict';
/**
 * ui.js — HUD updates (money, stats, carry bar, upgrade panel, action prompt)
 * ==============================================================================
 */

import { room, SHOP_UPGRADES, MAX_UPGRADE_LEVEL, ITEM_CATALOG, SHELF_SLOTS, STORAGE_ZONE } from './state.js';
import { buyUpgrade } from './network.js';

const _upgradeButtons = {};

export function initUI() {
    const panel = document.getElementById('upgradePanel');
    panel.innerHTML = '';
    for (const key in SHOP_UPGRADES) {
        const btn = document.createElement('button');
        btn.className = 'upgradeBtn';
        btn.onclick = () => buyUpgrade(key);
        panel.appendChild(btn);
        _upgradeButtons[key] = btn;
    }
}

export function updateHUD() {
    const shop = room.shop;
    if (!shop) return;

    document.getElementById('moneyDisplay').textContent = `฿${Math.floor(shop.money)}`;
    document.getElementById('statsDisplay').textContent =
        `รับ ${shop.stats.served} คน · พลาด ${shop.stats.missed} คน`;

    for (const key in SHOP_UPGRADES) {
        const def = SHOP_UPGRADES[key];
        const lvl = shop.upgrades[key] || 0;
        const btn = _upgradeButtons[key];
        if (!btn) continue;
        if (lvl >= MAX_UPGRADE_LEVEL) {
            btn.textContent = `${def.name}\nสูงสุด`;
            btn.classList.add('maxed');
        } else {
            const cost = def.costs[lvl + 1];
            btn.textContent = `${def.name}\nLv${lvl}→${lvl + 1} (฿${cost})`;
            btn.classList.remove('maxed');
            btn.disabled = shop.money < cost;
        }
    }

    // Carry bar สำหรับตัวเอง
    const me = room.players[room.myId];
    const carryBar = document.getElementById('carryBar');
    carryBar.innerHTML = '';
    if (me) {
        me.carrying.forEach(itemType => {
            const item = ITEM_CATALOG[itemType];
            const div = document.createElement('div');
            div.className = 'carryIcon';
            div.textContent = item ? item.icon : '?';
            carryBar.appendChild(div);
        });
    }
}

export function showActionPrompt(text) {
    const el = document.getElementById('actionPrompt');
    if (!text) { el.style.display = 'none'; return; }
    el.textContent = text;
    el.style.display = 'block';
}

export function hideLoadScreen() {
    document.getElementById('loadScreen').classList.add('hidden');
}

/**
 * หาว่าตำแหน่งโลก (wx, wy) อยู่ใกล้จุด interactive อะไรบ้าง (storage / shelf)
 * คืนค่า { type: 'storage'|'shelf', target } หรือ null
 */
export function findInteractionAt(wx, wy) {
    if (wx >= STORAGE_ZONE.x && wx <= STORAGE_ZONE.x + STORAGE_ZONE.w &&
        wy >= STORAGE_ZONE.y && wy <= STORAGE_ZONE.y + STORAGE_ZONE.h) {
        return { type: 'storage' };
    }
    for (const slot of SHELF_SLOTS) {
        const d = Math.hypot(wx - slot.x, wy - slot.y);
        if (d < 55) return { type: 'shelf', target: slot };
    }
    return null;
}
