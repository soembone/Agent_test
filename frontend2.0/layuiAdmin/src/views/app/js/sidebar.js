import { sidebar as sidebarElement, sidebarToggleIcon as toggleIconElement } from './domElements.js';

export function toggleSidebar() {
    const isCollapsed = sidebarElement.classList.contains('collapsed');
    if (isCollapsed) {
        sidebarElement.classList.remove('collapsed');
        toggleIconElement.src = '../../../../assets/images/sidebar_in.png';
        toggleIconElement.alt = '收起';
        localStorage.setItem('sidebarCollapsed', 'false');
    } else {
        sidebarElement.classList.add('collapsed');
        toggleIconElement.src = '../../../../assets/images/sidebar_out.png';
        toggleIconElement.alt = '展开';
        localStorage.setItem('sidebarCollapsed', 'true');
    }
}

export function initializeSidebarState() {
    const isCollapsed = localStorage.getItem('sidebarCollapsed') !== 'false'; // 改为默认收起
    if (isCollapsed) {
        sidebarElement.classList.add('collapsed');
        toggleIconElement.src = '../../../../assets/images/sidebar_out.png';
        toggleIconElement.alt = '展开';
    } else {
        sidebarElement.classList.remove('collapsed');
        toggleIconElement.src = '../../../../assets/images/sidebar_in.png';
        toggleIconElement.alt = '收起';
    }
}