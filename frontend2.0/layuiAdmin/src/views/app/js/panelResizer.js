import * as DOM from './domElements.js';

const MIN_CHAT_WIDTH = 650; // px
const RESIZER_WIDTH = DOM.resizer ? 8 : 0;
const DATA_VIEW_SNAP_CLOSE_WIDTH = 30; // 视图宽度小于此值吸附关闭


let initialMouseX = 0;
let initialChatWidth = 0;
let initialDataViewWidth = 0;
let isResizing = false;

function handlePanelMouseMove(e) {
    if (!isResizing) return;

    const dx = e.clientX - initialMouseX;
    const parentWidth = DOM.chatInterfaceWrapper.parentElement.offsetWidth;

    let newChatWidth = initialChatWidth + dx;
    let newDataViewWidth = initialDataViewWidth - dx;

    // 当前有效的拖动条宽度，如果数据视图关闭则为0
    let currentEffectiveResizerWidth = RESIZER_WIDTH;

    // 吸附关闭
    if (initialDataViewWidth > 0 && newDataViewWidth < DATA_VIEW_SNAP_CLOSE_WIDTH) {
        newDataViewWidth = 0;
    }

    if (newDataViewWidth <= 0) { // 数据视图关闭
        newDataViewWidth = 0;
        currentEffectiveResizerWidth = 0; 
        if (DOM.resizer) {
            DOM.resizer.style.display = 'none'; // 隐藏拖动条
        }
        newChatWidth = parentWidth; // 聊天界面占据全宽
    } else { // 数据视图打开
        if (DOM.resizer) {
            DOM.resizer.style.display = 'block'; // 确保拖动条可见
        }

        // 计算聊天界面宽度
        newChatWidth = parentWidth - newDataViewWidth - currentEffectiveResizerWidth;

        // 强制聊天界面的最小宽度
        if (newChatWidth < MIN_CHAT_WIDTH) {
            newChatWidth = MIN_CHAT_WIDTH;
            // 如果聊天界面达到最小宽度，重新计算数据视图宽度
            newDataViewWidth = parentWidth - newChatWidth - currentEffectiveResizerWidth;
            // 吸附关闭数据视图
            if (newDataViewWidth < DATA_VIEW_SNAP_CLOSE_WIDTH) {
                newDataViewWidth = 0; // 关闭数据视图
                currentEffectiveResizerWidth = 0;
                if (DOM.resizer) {
                    DOM.resizer.style.display = 'none';
                }
                newChatWidth = parentWidth; // 聊天界面全宽
            } 
            // 确保不为负
            if (newDataViewWidth < 0) {
                newDataViewWidth = 0;
            }
        }
    }

    // 最终检查宽度值
    if (newChatWidth < 0) newChatWidth = 0;
    if (newDataViewWidth < 0) newDataViewWidth = 0; 

    // 确保聊天界面占据全部宽度且拖动条隐藏
    if (newDataViewWidth === 0) {
        if (DOM.resizer && DOM.resizer.style.display !== 'none') {
            DOM.resizer.style.display = 'none';
        }
        newChatWidth = parentWidth; // 确保聊天界面占据全部宽度
    }

    DOM.chatInterfaceWrapper.style.width = `${newChatWidth}px`;
    DOM.dataViewContainer.style.width = `${newDataViewWidth}px`;
}

function handlePanelMouseUp() {
    if (!isResizing) return;
    isResizing = false;
    document.removeEventListener('mousemove', handlePanelMouseMove);
    document.removeEventListener('mouseup', handlePanelMouseUp);

    document.body.style.cursor = '';
    document.body.style.userSelect = '';

    DOM.chatInterfaceWrapper.classList.remove('no-transition');
    DOM.dataViewContainer.classList.remove('no-transition');
}

export function initializePanelResizer() {
    if (DOM.resizer && DOM.chatInterfaceWrapper && DOM.dataViewContainer) {
        DOM.resizer.addEventListener('mousedown', (e) => {
            e.preventDefault();
            isResizing = true;
            initialMouseX = e.clientX;
            initialChatWidth = DOM.chatInterfaceWrapper.offsetWidth;
            initialDataViewWidth = DOM.dataViewContainer.offsetWidth;

            document.body.style.cursor = 'col-resize';
            document.body.style.userSelect = 'none';

            if (parseFloat(DOM.dataViewContainer.style.width) > 0 || DOM.dataViewContainer.offsetWidth > 0) {
                DOM.chatInterfaceWrapper.classList.add('no-transition');
                DOM.dataViewContainer.classList.add('no-transition');
            }

            document.addEventListener('mousemove', handlePanelMouseMove);
            document.addEventListener('mouseup', handlePanelMouseUp);
        });
    }
}

export function getResizerConstants() {
    return {
        MIN_CHAT_WIDTH,
        RESIZER_WIDTH
    };
}