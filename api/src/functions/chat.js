const { app } = require('@azure/functions');

app.http('chat', {
    methods: ['POST'],
    authLevel: 'anonymous',
    handler: async (request, context) => {
        // CORS headers
        const corsHeaders = {
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        };

        // Handle preflight
        if (request.method === 'OPTIONS') {
            return { status: 204, headers: corsHeaders };
        }

        try {
            // Get config from environment variables (secure)
            const endpoint = process.env.AZURE_OPENAI_ENDPOINT;
            const apiKey = process.env.AZURE_OPENAI_API_KEY;
            const deployment = process.env.AZURE_OPENAI_DEPLOYMENT || 'gpt-4.1';
            const apiVersion = process.env.AZURE_OPENAI_API_VERSION || '2025-04-01-preview';

            if (!endpoint || !apiKey) {
                return {
                    status: 500,
                    headers: { ...corsHeaders, 'Content-Type': 'application/json' },
                    body: JSON.stringify({ error: 'API not configured' })
                };
            }

            // Parse request body
            const body = await request.json();
            const { messages } = body;

            if (!messages || !Array.isArray(messages)) {
                return {
                    status: 400,
                    headers: { ...corsHeaders, 'Content-Type': 'application/json' },
                    body: JSON.stringify({ error: 'Messages array required' })
                };
            }

            // Call Azure OpenAI with streaming
            const url = `${endpoint}/openai/deployments/${deployment}/chat/completions?api-version=${apiVersion}`;
            
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'api-key': apiKey
                },
                body: JSON.stringify({
                    messages,
                    max_completion_tokens: 2500,
                    stream: true
                })
            });

            if (!response.ok) {
                const errorData = await response.text();
                context.log('Azure OpenAI Error:', errorData);
                return {
                    status: response.status,
                    headers: { ...corsHeaders, 'Content-Type': 'application/json' },
                    body: JSON.stringify({ error: 'AI service error', details: errorData })
                };
            }

            // Stream SSE response back to client
            return {
                status: 200,
                headers: {
                    ...corsHeaders,
                    'Content-Type': 'text/event-stream',
                    'Cache-Control': 'no-cache',
                    'Connection': 'keep-alive'
                },
                body: response.body
            };

        } catch (error) {
            context.log('Error:', error);
            return {
                status: 500,
                headers: { ...corsHeaders, 'Content-Type': 'application/json' },
                body: JSON.stringify({ error: error.message })
            };
        }
    }
});
