export function autoResizeTextarea(textarea) {
    if (!textarea || textarea.tagName.toLowerCase() !== 'textarea') {
        return;
    }

    const computedStyle = window.getComputedStyle(textarea);
    const lineHeight = parseFloat(computedStyle.lineHeight);
    const paddingTop = parseFloat(computedStyle.paddingTop);
    const paddingBottom = parseFloat(computedStyle.paddingBottom);

    const maxTextContentHeight = lineHeight * 5;
    const elementMaxHeight = maxTextContentHeight + paddingTop + paddingBottom;

    textarea.style.height = 'auto';
    const currentScrollHeight = textarea.scrollHeight;

    if (currentScrollHeight > elementMaxHeight) {
        textarea.style.height = `${elementMaxHeight}px`;
        textarea.style.overflowY = 'auto';
    } else {
        textarea.style.height = `${currentScrollHeight}px`;
        textarea.style.overflowY = 'hidden';
    }
}