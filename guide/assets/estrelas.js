// SPDX-License-Identifier: AGPL-3.0-only
import { mountStarfieldDepth } from '../yutheme/effects/starfield.js';

const layer = document.querySelector('#fundo-estrelado');
if (layer instanceof HTMLElement) mountStarfieldDepth(layer);
