// activeInventoryStore.js — Shared in-memory inventory cache for BOM forms

let activeInventory = [];

export function getActiveInventory() {
  return activeInventory;
}

export function setActiveInventory(list) {
  if (Array.isArray(list)) {
    activeInventory = list;
  }
  return activeInventory;
}
