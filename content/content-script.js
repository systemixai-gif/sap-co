// ARIA Chrome Extension - Content Script
// Injects ARIA functionality into web pages

class AriaContentScript {
    constructor() {
        this.isInjected = false;
        this.ariaWidget = null;
        this.currentPlatform = this.detectPlatform();
        this.init();
    }

    init() {
        // Wait for page to load
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.injectAria());
        } else {
            this.injectAria();
        }

        // Listen for messages from popup
        chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
            this.handleMessage(request, sender, sendResponse);
        });
    }

    detectPlatform() {
        const hostname = window.location.hostname.toLowerCase();
        
        if (hostname.includes('salesforce.com')) return 'salesforce';
        if (hostname.includes('hubspot.com')) return 'hubspot';
        if (hostname.includes('slack.com')) return 'slack';
        if (hostname.includes('teams.microsoft.com')) return 'teams';
        if (hostname.includes('zoom.us')) return 'zoom';
        if (hostname.includes('gmail.com')) return 'gmail';
        if (hostname.includes('outlook.com')) return 'outlook';
        
        return 'unknown';
    }

    injectAria() {
        if (this.isInjected) return;

        this.createAriaWidget();
        this.setupPlatformIntegration();
        this.isInjected = true;
    }

    createAriaWidget() {
        // Create floating ARIA widget
        this.ariaWidget = document.createElement('div');
        this.ariaWidget.id = 'aria-widget';
        this.ariaWidget.innerHTML = `
            <div class="aria-widget-container">
                <div class="aria-widget-button" id="ariaWidgetBtn">
                    <div class="aria-logo">A</div>
                    <div class="aria-pulse"></div>
                </div>
                <div class="aria-widget-panel" id="ariaWidgetPanel" style="display: none;">
                    <div class="aria-panel-header">
                        <span class="aria-panel-title">ARIA Assistant</span>
                        <button class="aria-panel-close" id="ariaPanelClose">×</button>
                    </div>
                    <div class="aria-panel-content">
                        <button class="aria-action-btn" id="ariaVoiceBtn">
                            🎤 Voice Command
                        </button>
                        <div class="aria-quick-actions">
                            <button class="aria-quick-btn" data-action="email">📧</button>
                            <button class="aria-quick-btn" data-action="report">📊</button>
                            <button class="aria-quick-btn" data-action="schedule">📅</button>
                            <button class="aria-quick-btn" data-action="task">✅</button>
                        </div>
                        <div class="aria-suggestions">
                            <div class="aria-suggestion-title">Smart Suggestions</div>
                            <div class="aria-suggestion-list" id="ariaSuggestionList">
                                <!-- Suggestions will be populated here -->
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;

        document.body.appendChild(this.ariaWidget);
        this.setupWidgetEvents();
    }

    setupWidgetEvents() {
        const widgetBtn = document.getElementById('ariaWidgetBtn');
        const widgetPanel = document.getElementById('ariaWidgetPanel');
        const panelClose = document.getElementById('ariaPanelClose');
        const voiceBtn = document.getElementById('ariaVoiceBtn');

        // Toggle panel
        widgetBtn.addEventListener('click', () => {
            const isVisible = widgetPanel.style.display !== 'none';
            widgetPanel.style.display = isVisible ? 'none' : 'block';
            
            if (!isVisible) {
                this.loadPlatformSuggestions();
            }
        });

        // Close panel
        panelClose.addEventListener('click', () => {
            widgetPanel.style.display = 'none';
        });

        // Voice command
        voiceBtn.addEventListener('click', () => {
            this.startVoiceCommand();
        });

        // Quick actions
        document.querySelectorAll('.aria-quick-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const action = btn.dataset.action;
                this.executeQuickAction(action);
            });
        });

        // Make widget draggable
        this.makeDraggable(widgetBtn);
    }

    makeDraggable(element) {
        let isDragging = false;
        let currentX;
        let currentY;
        let initialX;
        let initialY;
        let xOffset = 0;
        let yOffset = 0;

        element.addEventListener('mousedown', dragStart);
        document.addEventListener('mousemove', drag);
        document.addEventListener('mouseup', dragEnd);

        function dragStart(e) {
            if (e.target === element) {
                initialX = e.clientX - xOffset;
                initialY = e.clientY - yOffset;
                isDragging = true;
            }
        }

        function drag(e) {
            if (isDragging) {
                e.preventDefault();
                currentX = e.clientX - initialX;
                currentY = e.clientY - initialY;
                xOffset = currentX;
                yOffset = currentY;
                
                element.parentElement.style.transform = `translate(${currentX}px, ${currentY}px)`;
            }
        }

        function dragEnd() {
            initialX = currentX;
            initialY = currentY;
            isDragging = false;
        }
    }

    setupPlatformIntegration() {
        switch (this.currentPlatform) {
            case 'salesforce':
                this.setupSalesforceIntegration();
                break;
            case 'hubspot':
                this.setupHubSpotIntegration();
                break;
            case 'slack':
                this.setupSlackIntegration();
                break;
            case 'gmail':
                this.setupGmailIntegration();
                break;
            default:
                this.setupGenericIntegration();
        }
    }

    setupSalesforceIntegration() {
        // Add Salesforce-specific functionality
        this.observePageChanges(() => {
            this.updateSalesforceSuggestions();
        });
    }

    setupHubSpotIntegration() {
        // Add HubSpot-specific functionality
        this.observePageChanges(() => {
            this.updateHubSpotSuggestions();
        });
    }

    setupSlackIntegration() {
        // Add Slack-specific functionality
        this.observePageChanges(() => {
            this.updateSlackSuggestions();
        });
    }

    setupGmailIntegration() {
        // Add Gmail-specific functionality
        this.observePageChanges(() => {
            this.updateGmailSuggestions();
        });
    }

    setupGenericIntegration() {
        // Generic web page integration
        this.loadGenericSuggestions();
    }

    observePageChanges(callback) {
        const observer = new MutationObserver(callback);
        observer.observe(document.body, {
            childList: true,
            subtree: true
        });
    }

    loadPlatformSuggestions() {
        const suggestionList = document.getElementById('ariaSuggestionList');
        if (!suggestionList) return;

        const suggestions = this.getPlatformSuggestions();
        
        suggestionList.innerHTML = suggestions.map(suggestion => `
            <div class="aria-suggestion-item" data-action="${suggestion.action}">
                <div class="aria-suggestion-icon">${suggestion.icon}</div>
                <div class="aria-suggestion-text">
                    <div class="aria-suggestion-title">${suggestion.title}</div>
                    <div class="aria-suggestion-desc">${suggestion.description}</div>
                </div>
                <div class="aria-suggestion-confidence">${suggestion.confidence}%</div>
            </div>
        `).join('');

        // Add click handlers
        suggestionList.querySelectorAll('.aria-suggestion-item').forEach(item => {
            item.addEventListener('click', () => {
                const action = item.dataset.action;
                this.executeSuggestion(action);
            });
        });
    }

    getPlatformSuggestions() {
        const platformSuggestions = {
            salesforce: [
                {
                    icon: '📧',
                    title: 'Follow-up Email',
                    description: 'Create follow-up for this lead',
                    confidence: 94,
                    action: 'salesforce-followup'
                },
                {
                    icon: '📊',
                    title: 'Update Opportunity',
                    description: 'Update opportunity stage',
                    confidence: 89,
                    action: 'salesforce-opportunity'
                }
            ],
            hubspot: [
                {
                    icon: '🎯',
                    title: 'Lead Scoring',
                    description: 'Update lead score based on activity',
                    confidence: 92,
                    action: 'hubspot-scoring'
                },
                {
                    icon: '📈',
                    title: 'Campaign Analysis',
                    description: 'Analyze campaign performance',
                    confidence: 87,
                    action: 'hubspot-campaign'
                }
            ],
            slack: [
                {
                    icon: '💬',
                    title: 'Smart Reply',
                    description: 'Generate contextual response',
                    confidence: 91,
                    action: 'slack-reply'
                },
                {
                    icon: '📋',
                    title: 'Meeting Summary',
                    description: 'Summarize channel discussion',
                    confidence: 85,
                    action: 'slack-summary'
                }
            ],
            gmail: [
                {
                    icon: '✍️',
                    title: 'Smart Compose',
                    description: 'AI-powered email composition',
                    confidence: 93,
                    action: 'gmail-compose'
                },
                {
                    icon: '🏷️',
                    title: 'Auto-Label',
                    description: 'Automatically categorize emails',
                    confidence: 88,
                    action: 'gmail-label'
                }
            ]
        };

        return platformSuggestions[this.currentPlatform] || [
            {
                icon: '🤖',
                title: 'AI Analysis',
                description: 'Analyze current page content',
                confidence: 85,
                action: 'generic-analysis'
            }
        ];
    }

    startVoiceCommand() {
        // Send message to background script to handle voice
        chrome.runtime.sendMessage({
            action: 'startVoiceCommand',
            platform: this.currentPlatform,
            url: window.location.href
        });
    }

    executeQuickAction(action) {
        this.showProcessingIndicator(`Executing ${action}...`);
        
        // Send to background script
        chrome.runtime.sendMessage({
            action: 'executeQuickAction',
            type: action,
            platform: this.currentPlatform,
            url: window.location.href,
            pageData: this.extractPageData()
        });
    }

    executeSuggestion(action) {
        this.showProcessingIndicator('Processing suggestion...');
        
        chrome.runtime.sendMessage({
            action: 'executeSuggestion',
            type: action,
            platform: this.currentPlatform,
            url: window.location.href,
            pageData: this.extractPageData()
        });
    }

    extractPageData() {
        // Extract relevant data from current page
        const data = {
            title: document.title,
            url: window.location.href,
            platform: this.currentPlatform
        };

        // Platform-specific data extraction
        switch (this.currentPlatform) {
            case 'salesforce':
                data.recordId = this.extractSalesforceRecordId();
                data.recordType = this.extractSalesforceRecordType();
                break;
            case 'hubspot':
                data.contactId = this.extractHubSpotContactId();
                break;
            case 'gmail':
                data.emailSubject = this.extractGmailSubject();
                data.emailSender = this.extractGmailSender();
                break;
        }

        return data;
    }

    extractSalesforceRecordId() {
        const url = window.location.href;
        const match = url.match(/\/([a-zA-Z0-9]{15,18})\//);
        return match ? match[1] : null;
    }

    extractSalesforceRecordType() {
        const breadcrumb = document.querySelector('.slds-breadcrumb');
        return breadcrumb ? breadcrumb.textContent.trim() : null;
    }

    extractHubSpotContactId() {
        const url = window.location.href;
        const match = url.match(/\/contact\/(\d+)/);
        return match ? match[1] : null;
    }

    extractGmailSubject() {
        const subjectElement = document.querySelector('[data-legacy-thread-id] h2');
        return subjectElement ? subjectElement.textContent.trim() : null;
    }

    extractGmailSender() {
        const senderElement = document.querySelector('[email]');
        return senderElement ? senderElement.getAttribute('email') : null;
    }

    showProcessingIndicator(message) {
        const widget = document.getElementById('aria-widget');
        if (widget) {
            widget.classList.add('processing');
            
            // Show temporary notification
            const notification = document.createElement('div');
            notification.className = 'aria-notification';
            notification.textContent = message;
            widget.appendChild(notification);
            
            setTimeout(() => {
                widget.classList.remove('processing');
                if (notification.parentNode) {
                    notification.parentNode.removeChild(notification);
                }
            }, 2000);
        }
    }

    handleMessage(request, sender, sendResponse) {
        switch (request.action) {
            case 'toggleWidget':
                this.toggleWidget();
                break;
            case 'executeAction':
                this.executeQuickAction(request.type);
                break;
            case 'showNotification':
                this.showNotification(request.message, request.type);
                break;
        }
    }

    toggleWidget() {
        const widgetPanel = document.getElementById('ariaWidgetPanel');
        if (widgetPanel) {
            const isVisible = widgetPanel.style.display !== 'none';
            widgetPanel.style.display = isVisible ? 'none' : 'block';
        }
    }

    showNotification(message, type = 'info') {
        const notification = document.createElement('div');
        notification.className = `aria-page-notification aria-${type}`;
        notification.textContent = message;
        
        document.body.appendChild(notification);
        
        setTimeout(() => {
            if (notification.parentNode) {
                notification.parentNode.removeChild(notification);
            }
        }, 4000);
    }
}

// Initialize content script
new AriaContentScript();

