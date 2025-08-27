// ARIA Chrome Extension - Background Script

class AriaBackground {
    constructor() {
        this.apiEndpoint = 'http://localhost:5000'; // Local backend
        this.isConnected = false;
        this.init();
    }

    init() {
        // Extension installation
        chrome.runtime.onInstalled.addListener((details) => {
            this.handleInstallation(details);
        });

        // Message handling
        chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
            this.handleMessage(request, sender, sendResponse);
            return true; // Keep message channel open for async responses
        });

        // Tab updates
        chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
            this.handleTabUpdate(tabId, changeInfo, tab);
        });

        // Context menu
        this.setupContextMenu();

        // Periodic health check
        this.startHealthCheck();
    }

    handleInstallation(details) {
        if (details.reason === 'install') {
            // First time installation
            this.showWelcomeNotification();
            this.openOnboardingPage();
        } else if (details.reason === 'update') {
            // Extension update
            this.showUpdateNotification();
        }
    }

    handleMessage(request, sender, sendResponse) {
        switch (request.action) {
            case 'startVoiceCommand':
                this.handleVoiceCommand(request, sendResponse);
                break;
            case 'executeQuickAction':
                this.executeQuickAction(request, sendResponse);
                break;
            case 'executeSuggestion':
                this.executeSuggestion(request, sendResponse);
                break;
            case 'checkBackendStatus':
                this.checkBackendStatus(sendResponse);
                break;
            case 'getIntegrationStatus':
                this.getIntegrationStatus(sendResponse);
                break;
            case 'connectIntegration':
                this.connectIntegration(request, sendResponse);
                break;
            case 'disconnectIntegration':
                this.disconnectIntegration(request, sendResponse);
                break;
            default:
                sendResponse({ error: 'Unknown action' });
        }
    }

    handleTabUpdate(tabId, changeInfo, tab) {
        if (changeInfo.status === 'complete' && tab.url) {
            // Inject content script if needed
            this.injectContentScript(tabId, tab.url);
        }
    }

    async injectContentScript(tabId, url) {
        try {
            // Check if we should inject on this domain
            if (this.shouldInjectOnDomain(url)) {
                await chrome.scripting.executeScript({
                    target: { tabId: tabId },
                    files: ['content/content-script.js']
                });

                await chrome.scripting.insertCSS({
                    target: { tabId: tabId },
                    files: ['content/content-styles.css']
                });
            }
        } catch (error) {
            console.log('Content script injection failed:', error);
        }
    }

    shouldInjectOnDomain(url) {
        const supportedDomains = [
            'salesforce.com',
            'hubspot.com',
            'slack.com',
            'teams.microsoft.com',
            'zoom.us',
            'gmail.com',
            'outlook.com'
        ];

        return supportedDomains.some(domain => url.includes(domain));
    }

    setupContextMenu() {
        chrome.contextMenus.create({
            id: 'aria-analyze',
            title: 'Analyze with ARIA',
            contexts: ['selection', 'page']
        });

        chrome.contextMenus.create({
            id: 'aria-automate',
            title: 'Create Automation',
            contexts: ['selection', 'page']
        });

        chrome.contextMenus.onClicked.addListener((info, tab) => {
            this.handleContextMenuClick(info, tab);
        });
    }

    handleContextMenuClick(info, tab) {
        switch (info.menuItemId) {
            case 'aria-analyze':
                this.analyzeSelection(info, tab);
                break;
            case 'aria-automate':
                this.createAutomation(info, tab);
                break;
        }
    }

    async analyzeSelection(info, tab) {
        const selectedText = info.selectionText || '';
        
        try {
            const response = await this.callBackendAPI('/api/ai/analyze', {
                text: selectedText,
                url: tab.url,
                context: 'context_menu'
            });

            this.showNotification('Analysis complete!', 'ARIA has analyzed the selected content.');
            
            // Send results to content script
            chrome.tabs.sendMessage(tab.id, {
                action: 'showAnalysisResults',
                results: response.data
            });
        } catch (error) {
            this.showNotification('Analysis failed', 'Could not analyze the selected content.');
        }
    }

    async createAutomation(info, tab) {
        const selectedText = info.selectionText || '';
        
        try {
            const response = await this.callBackendAPI('/api/workflows/create', {
                text: selectedText,
                url: tab.url,
                context: 'context_menu'
            });

            this.showNotification('Automation created!', 'ARIA has created an automation workflow.');
            
            // Send results to content script
            chrome.tabs.sendMessage(tab.id, {
                action: 'showAutomationCreated',
                workflow: response.data
            });
        } catch (error) {
            this.showNotification('Automation failed', 'Could not create automation workflow.');
        }
    }

    async handleVoiceCommand(request, sendResponse) {
        try {
            // Process voice command through backend
            const response = await this.callBackendAPI('/api/ai/voice', {
                platform: request.platform,
                url: request.url,
                timestamp: Date.now()
            });

            sendResponse({ success: true, data: response.data });
        } catch (error) {
            sendResponse({ success: false, error: error.message });
        }
    }

    async executeQuickAction(request, sendResponse) {
        try {
            const response = await this.callBackendAPI('/api/tasks/execute', {
                type: request.type,
                platform: request.platform,
                url: request.url,
                pageData: request.pageData
            });

            // Show success notification
            this.showNotification(
                'Task completed!',
                `${request.type} action executed successfully.`
            );

            sendResponse({ success: true, data: response.data });
        } catch (error) {
            this.showNotification(
                'Task failed',
                `Could not execute ${request.type} action.`
            );
            sendResponse({ success: false, error: error.message });
        }
    }

    async executeSuggestion(request, sendResponse) {
        try {
            const response = await this.callBackendAPI('/api/ai/suggestion', {
                type: request.type,
                platform: request.platform,
                url: request.url,
                pageData: request.pageData
            });

            this.showNotification(
                'Suggestion executed!',
                'ARIA has completed the suggested action.'
            );

            sendResponse({ success: true, data: response.data });
        } catch (error) {
            this.showNotification(
                'Suggestion failed',
                'Could not execute the suggested action.'
            );
            sendResponse({ success: false, error: error.message });
        }
    }

    async checkBackendStatus(sendResponse) {
        try {
            const response = await fetch(`${this.apiEndpoint}/health`);
            const data = await response.json();
            
            this.isConnected = response.ok;
            sendResponse({ 
                connected: this.isConnected, 
                status: data.status,
                version: data.version 
            });
        } catch (error) {
            this.isConnected = false;
            sendResponse({ 
                connected: false, 
                error: 'Backend not available' 
            });
        }
    }

    async getIntegrationStatus(sendResponse) {
        try {
            const response = await this.callBackendAPI('/api/integrations/status');
            sendResponse({ success: true, integrations: response.data });
        } catch (error) {
            sendResponse({ success: false, error: error.message });
        }
    }

    async connectIntegration(request, sendResponse) {
        try {
            const response = await this.callBackendAPI('/api/integrations/connect', {
                platform: request.platform,
                credentials: request.credentials
            });

            this.showNotification(
                'Integration connected!',
                `Successfully connected to ${request.platform}.`
            );

            sendResponse({ success: true, data: response.data });
        } catch (error) {
            this.showNotification(
                'Connection failed',
                `Could not connect to ${request.platform}.`
            );
            sendResponse({ success: false, error: error.message });
        }
    }

    async disconnectIntegration(request, sendResponse) {
        try {
            const response = await this.callBackendAPI('/api/integrations/disconnect', {
                platform: request.platform
            });

            this.showNotification(
                'Integration disconnected',
                `Disconnected from ${request.platform}.`
            );

            sendResponse({ success: true, data: response.data });
        } catch (error) {
            sendResponse({ success: false, error: error.message });
        }
    }

    async callBackendAPI(endpoint, data = {}) {
        const response = await fetch(`${this.apiEndpoint}${endpoint}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        });

        if (!response.ok) {
            throw new Error(`API call failed: ${response.statusText}`);
        }

        return await response.json();
    }

    showNotification(title, message) {
        chrome.notifications.create({
            type: 'basic',
            iconUrl: 'icons/icon-48.png',
            title: title,
            message: message
        });
    }

    showWelcomeNotification() {
        this.showNotification(
            'Welcome to ARIA!',
            'Your AI business automation assistant is ready to help you be more productive.'
        );
    }

    showUpdateNotification() {
        this.showNotification(
            'ARIA Updated!',
            'ARIA has been updated with new features and improvements.'
        );
    }

    openOnboardingPage() {
        chrome.tabs.create({
            url: chrome.runtime.getURL('onboarding/onboarding.html')
        });
    }

    startHealthCheck() {
        // Check backend connection every 30 seconds
        setInterval(() => {
            this.checkBackendConnection();
        }, 30000);

        // Initial check
        this.checkBackendConnection();
    }

    async checkBackendConnection() {
        try {
            const response = await fetch(`${this.apiEndpoint}/health`);
            const wasConnected = this.isConnected;
            this.isConnected = response.ok;

            // Notify if connection status changed
            if (!wasConnected && this.isConnected) {
                this.showNotification(
                    'ARIA Connected',
                    'Successfully connected to ARIA backend service.'
                );
            } else if (wasConnected && !this.isConnected) {
                this.showNotification(
                    'ARIA Disconnected',
                    'Lost connection to ARIA backend service.'
                );
            }
        } catch (error) {
            const wasConnected = this.isConnected;
            this.isConnected = false;

            if (wasConnected) {
                this.showNotification(
                    'ARIA Offline',
                    'ARIA backend service is not available.'
                );
            }
        }
    }
}

// Initialize background script
new AriaBackground();

