import React, { useState, useRef, useEffect } from 'react';
import '@/App.css';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { toast } from 'sonner';
import axios from 'axios';
import { Upload, Link, BarChart3, MessageSquare, Loader2, FileSpreadsheet, TrendingUp, Database } from 'lucide-react';
import { BarChart, Bar, LineChart, Line, PieChart, Pie, Cell, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const COLORS = ['#667eea', '#764ba2', '#f093fb', '#4facfe', '#43e97b', '#fa709a'];

function App() {
  const [activeTab, setActiveTab] = useState('upload');
  const [uploading, setUploading] = useState(false);
  const [datasets, setDatasets] = useState([]);
  const [selectedDataset, setSelectedDataset] = useState(null);
  const [googleSheetUrl, setGoogleSheetUrl] = useState('');
  const [chatMessage, setChatMessage] = useState('');
  const [chatHistory, setChatHistory] = useState([]);
  const [chatLoading, setChatLoading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef(null);
  const chatEndRef = useRef(null);

  useEffect(() => {
    fetchDatasets();
  }, []);

  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [chatHistory]);

  const fetchDatasets = async () => {
    try {
      const response = await axios.get(`${API}/datasets`);
      setDatasets(response.data);
      if (response.data.length > 0 && !selectedDataset) {
        setSelectedDataset(response.data[0]);
      }
    } catch (error) {
      console.error('Error fetching datasets:', error);
      toast.error('Failed to fetch datasets');
    }
  };

  const handleFileUpload = async (file) => {
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    setUploading(true);
    try {
      const response = await axios.post(`${API}/upload`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      toast.success('File uploaded and analyzed successfully!');
      setSelectedDataset(response.data);
      await fetchDatasets();
      setActiveTab('dashboard');
    } catch (error) {
      console.error('Error uploading file:', error);
      toast.error(error.response?.data?.detail || 'Failed to upload file');
    } finally {
      setUploading(false);
    }
  };

  const handleGoogleSheets = async () => {
    if (!googleSheetUrl) {
      toast.error('Please enter a Google Sheets URL');
      return;
    }

    setUploading(true);
    try {
      const response = await axios.post(`${API}/google-sheets`, {
        url: googleSheetUrl,
        name: `Google Sheet - ${new Date().toLocaleDateString()}`
      });
      toast.success('Google Sheet processed successfully!');
      setSelectedDataset(response.data);
      await fetchDatasets();
      setGoogleSheetUrl('');
      setActiveTab('dashboard');
    } catch (error) {
      console.error('Error processing Google Sheet:', error);
      toast.error(error.response?.data?.detail || 'Failed to process Google Sheet');
    } finally {
      setUploading(false);
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setDragOver(true);
  };

  const handleDragLeave = () => {
    setDragOver(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFileUpload(file);
  };

  const handleSendMessage = async () => {
    if (!chatMessage.trim() || !selectedDataset) return;

    const userMessage = chatMessage;
    setChatMessage('');
    setChatHistory([...chatHistory, { role: 'user', content: userMessage }]);
    setChatLoading(true);

    try {
      const response = await axios.post(`${API}/chat`, {
        dataset_id: selectedDataset.id,
        message: userMessage,
        chat_history: chatHistory
      });
      setChatHistory(prev => [...prev, { role: 'assistant', content: response.data.response }]);
    } catch (error) {
      console.error('Error sending message:', error);
      toast.error('Failed to get response');
    } finally {
      setChatLoading(false);
    }
  };

  const prepareChartData = () => {
    if (!selectedDataset || !selectedDataset.summary_stats) return null;

    const { summary_stats, columns_info } = selectedDataset;
    const numericCols = columns_info.filter(col => col.data_type === 'numeric');
    const categoricalCols = columns_info.filter(col => col.data_type === 'categorical');

    // Bar chart data - categorical summary
    const barData = [];
    if (summary_stats.categorical_summary) {
      const firstCat = Object.keys(summary_stats.categorical_summary)[0];
      if (firstCat) {
        const catData = summary_stats.categorical_summary[firstCat];
        Object.entries(catData).slice(0, 6).forEach(([key, value]) => {
          barData.push({ name: key, value: value });
        });
      }
    }

    // Line chart data - numeric trends
    const lineData = [];
    if (summary_stats.numeric_summary && selectedDataset.data_preview) {
      const firstNumeric = numericCols[0]?.name;
      if (firstNumeric) {
        selectedDataset.data_preview.slice(0, 10).forEach((row, idx) => {
          lineData.push({ index: idx + 1, value: row[firstNumeric] });
        });
      }
    }

    // Pie chart data - distribution
    const pieData = [];
    if (summary_stats.categorical_summary) {
      const firstCat = Object.keys(summary_stats.categorical_summary)[0];
      if (firstCat) {
        const catData = summary_stats.categorical_summary[firstCat];
        Object.entries(catData).slice(0, 5).forEach(([key, value]) => {
          pieData.push({ name: key, value: value });
        });
      }
    }

    return { barData, lineData, pieData, numericCols, categoricalCols };
  };

  const chartData = prepareChartData();

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 via-blue-50 to-purple-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="bg-gradient-to-br from-purple-600 to-blue-600 p-2 rounded-lg">
                <BarChart3 className="h-6 w-6 text-white" data-testid="app-logo" />
              </div>
              <h1 className="text-2xl font-bold text-gray-900" data-testid="app-title">DataViz AI</h1>
            </div>
            <div className="flex items-center space-x-4">
              <span className="text-sm text-gray-600" data-testid="dataset-count">{datasets.length} Datasets</span>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
          <TabsList className="grid w-full grid-cols-3 lg:w-[600px]" data-testid="main-tabs">
            <TabsTrigger value="upload" className="space-x-2" data-testid="upload-tab">
              <Upload className="h-4 w-4" />
              <span>Upload</span>
            </TabsTrigger>
            <TabsTrigger value="dashboard" className="space-x-2" data-testid="dashboard-tab">
              <BarChart3 className="h-4 w-4" />
              <span>Dashboard</span>
            </TabsTrigger>
            <TabsTrigger value="chat" className="space-x-2" data-testid="chat-tab">
              <MessageSquare className="h-4 w-4" />
              <span>Chat</span>
            </TabsTrigger>
          </TabsList>

          {/* Upload Tab */}
          <TabsContent value="upload" className="space-y-6">
            <div className="grid md:grid-cols-2 gap-6">
              {/* File Upload */}
              <Card className="dashboard-card" data-testid="file-upload-card">
                <CardHeader>
                  <CardTitle className="flex items-center space-x-2">
                    <FileSpreadsheet className="h-5 w-5" />
                    <span>Upload Excel File</span>
                  </CardTitle>
                  <CardDescription>Supported formats: .xlsx, .xls, .csv</CardDescription>
                </CardHeader>
                <CardContent>
                  <div
                    className={`upload-zone ${dragOver ? 'drag-over' : ''}`}
                    onDragOver={handleDragOver}
                    onDragLeave={handleDragLeave}
                    onDrop={handleDrop}
                    onClick={() => fileInputRef.current?.click()}
                    data-testid="file-upload-zone"
                  >
                    <Upload className="h-12 w-12 mx-auto mb-4 text-gray-400" />
                    <p className="text-lg font-medium text-gray-700 mb-2">Drop your file here</p>
                    <p className="text-sm text-gray-500">or click to browse</p>
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept=".xlsx,.xls,.csv"
                      className="hidden"
                      onChange={(e) => handleFileUpload(e.target.files[0])}
                      data-testid="file-input"
                    />
                  </div>
                  {uploading && (
                    <div className="mt-4 flex items-center justify-center space-x-2 text-purple-600" data-testid="upload-loading">
                      <Loader2 className="h-5 w-5 animate-spin" />
                      <span>Analyzing your data...</span>
                    </div>
                  )}
                </CardContent>
              </Card>

              {/* Google Sheets */}
              <Card className="dashboard-card" data-testid="google-sheets-card">
                <CardHeader>
                  <CardTitle className="flex items-center space-x-2">
                    <Link className="h-5 w-5" />
                    <span>Google Sheets Link</span>
                  </CardTitle>
                  <CardDescription>Paste a public Google Sheets link</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="space-y-2">
                    <Label htmlFor="sheets-url">Google Sheets URL</Label>
                    <Input
                      id="sheets-url"
                      placeholder="https://docs.google.com/spreadsheets/d/..."
                      value={googleSheetUrl}
                      onChange={(e) => setGoogleSheetUrl(e.target.value)}
                      data-testid="google-sheets-input"
                    />
                  </div>
                  <Button
                    onClick={handleGoogleSheets}
                    disabled={uploading || !googleSheetUrl}
                    className="w-full primary-button"
                    data-testid="google-sheets-submit"
                  >
                    {uploading ? (
                      <>
                        <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                        Processing...
                      </>
                    ) : (
                      'Process Sheet'
                    )}
                  </Button>
                </CardContent>
              </Card>
            </div>

            {/* Recent Datasets */}
            {datasets.length > 0 && (
              <Card className="dashboard-card" data-testid="recent-datasets-card">
                <CardHeader>
                  <CardTitle className="flex items-center space-x-2">
                    <Database className="h-5 w-5" />
                    <span>Recent Datasets</span>
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="grid gap-3">
                    {datasets.map((dataset) => (
                      <div
                        key={dataset.id}
                        className="flex items-center justify-between p-4 border border-gray-200 rounded-lg hover:border-purple-300 hover:bg-purple-50 transition-all cursor-pointer"
                        onClick={() => {
                          setSelectedDataset(dataset);
                          setActiveTab('dashboard');
                        }}
                        data-testid={`dataset-item-${dataset.id}`}
                      >
                        <div className="flex items-center space-x-3">
                          <FileSpreadsheet className="h-5 w-5 text-purple-600" />
                          <div>
                            <p className="font-medium text-gray-900">{dataset.name}</p>
                            <p className="text-sm text-gray-500">{dataset.row_count} rows • {dataset.columns_info.length} columns</p>
                          </div>
                        </div>
                        <Button size="sm" variant="ghost" data-testid={`view-dataset-${dataset.id}`}>View</Button>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* Dashboard Tab */}
          <TabsContent value="dashboard" className="space-y-6">
            {selectedDataset ? (
              <>
                {/* Dataset Header */}
                <Card className="dashboard-card" data-testid="dataset-header-card">
                  <CardHeader>
                    <CardTitle className="text-2xl" data-testid="dataset-name">{selectedDataset.name}</CardTitle>
                    <CardDescription data-testid="dataset-meta">
                      Uploaded on {new Date(selectedDataset.upload_date).toLocaleDateString()} • {selectedDataset.row_count} rows • {selectedDataset.columns_info.length} columns
                    </CardDescription>
                  </CardHeader>
                </Card>

                {/* Stats Overview */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                  <Card className="stat-card" data-testid="total-rows-card">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm opacity-90">Total Rows</p>
                        <p className="text-3xl font-bold mt-2" data-testid="total-rows">{selectedDataset.row_count}</p>
                      </div>
                      <Database className="h-10 w-10 opacity-80" />
                    </div>
                  </Card>
                  <Card className="stat-card" data-testid="total-columns-card">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm opacity-90">Total Columns</p>
                        <p className="text-3xl font-bold mt-2" data-testid="total-columns">{selectedDataset.columns_info.length}</p>
                      </div>
                      <BarChart3 className="h-10 w-10 opacity-80" />
                    </div>
                  </Card>
                  <Card className="stat-card" data-testid="data-types-card">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="text-sm opacity-90">Data Types</p>
                        <p className="text-3xl font-bold mt-2" data-testid="data-types">
                          {chartData?.numericCols.length || 0}N / {chartData?.categoricalCols.length || 0}C
                        </p>
                      </div>
                      <TrendingUp className="h-10 w-10 opacity-80" />
                    </div>
                  </Card>
                </div>

                {/* AI Insights */}
                <Card className="dashboard-card" data-testid="ai-insights-card">
                  <CardHeader>
                    <CardTitle className="flex items-center space-x-2">
                      <MessageSquare className="h-5 w-5" />
                      <span>AI-Powered Insights</span>
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="insight-box" data-testid="ai-insights-content">
                      <div className="prose max-w-none">
                        {selectedDataset.insights?.split('\n').map((line, idx) => (
                          <p key={idx} className="mb-2 text-gray-700">{line}</p>
                        ))}
                      </div>
                    </div>
                  </CardContent>
                </Card>

                {/* Charts */}
                {chartData && (
                  <div className="grid md:grid-cols-2 gap-6">
                    {/* Bar Chart */}
                    {chartData.barData.length > 0 && (
                      <Card className="dashboard-card" data-testid="bar-chart-card">
                        <CardHeader>
                          <CardTitle>Category Distribution</CardTitle>
                        </CardHeader>
                        <CardContent>
                          <ResponsiveContainer width="100%" height={300}>
                            <BarChart data={chartData.barData}>
                              <CartesianGrid strokeDasharray="3 3" />
                              <XAxis dataKey="name" />
                              <YAxis />
                              <Tooltip />
                              <Bar dataKey="value" fill="#667eea" />
                            </BarChart>
                          </ResponsiveContainer>
                        </CardContent>
                      </Card>
                    )}

                    {/* Line Chart */}
                    {chartData.lineData.length > 0 && (
                      <Card className="dashboard-card" data-testid="line-chart-card">
                        <CardHeader>
                          <CardTitle>Trend Analysis</CardTitle>
                        </CardHeader>
                        <CardContent>
                          <ResponsiveContainer width="100%" height={300}>
                            <LineChart data={chartData.lineData}>
                              <CartesianGrid strokeDasharray="3 3" />
                              <XAxis dataKey="index" />
                              <YAxis />
                              <Tooltip />
                              <Line type="monotone" dataKey="value" stroke="#764ba2" strokeWidth={2} />
                            </LineChart>
                          </ResponsiveContainer>
                        </CardContent>
                      </Card>
                    )}

                    {/* Pie Chart */}
                    {chartData.pieData.length > 0 && (
                      <Card className="dashboard-card" data-testid="pie-chart-card">
                        <CardHeader>
                          <CardTitle>Data Distribution</CardTitle>
                        </CardHeader>
                        <CardContent>
                          <ResponsiveContainer width="100%" height={300}>
                            <PieChart>
                              <Pie
                                data={chartData.pieData}
                                cx="50%"
                                cy="50%"
                                labelLine={false}
                                label={(entry) => entry.name}
                                outerRadius={80}
                                fill="#8884d8"
                                dataKey="value"
                              >
                                {chartData.pieData.map((entry, index) => (
                                  <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                                ))}
                              </Pie>
                              <Tooltip />
                            </PieChart>
                          </ResponsiveContainer>
                        </CardContent>
                      </Card>
                    )}
                  </div>
                )}
              </>
            ) : (
              <Card className="dashboard-card" data-testid="no-dataset-card">
                <CardContent className="flex flex-col items-center justify-center py-16">
                  <FileSpreadsheet className="h-16 w-16 text-gray-300 mb-4" />
                  <p className="text-lg text-gray-600">No dataset selected</p>
                  <p className="text-sm text-gray-500 mt-2">Upload a file to get started</p>
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* Chat Tab */}
          <TabsContent value="chat" className="space-y-6">
            {selectedDataset ? (
              <Card className="dashboard-card" data-testid="chat-interface-card">
                <CardHeader>
                  <CardTitle>Chat with Your Data</CardTitle>
                  <CardDescription>Ask questions about {selectedDataset.name}</CardDescription>
                </CardHeader>
                <CardContent>
                  {/* Chat History */}
                  <ScrollArea className="h-[400px] w-full pr-4 mb-4" data-testid="chat-history">
                    <div className="space-y-4">
                      {chatHistory.length === 0 ? (
                        <div className="text-center py-12" data-testid="chat-empty-state">
                          <MessageSquare className="h-12 w-12 text-gray-300 mx-auto mb-4" />
                          <p className="text-gray-600 font-medium">Start a conversation!</p>
                          <p className="text-sm text-gray-500 mt-2">Try asking:</p>
                          <div className="mt-4 space-y-2">
                            <p className="text-sm text-gray-600">• "What's the top-performing category?"</p>
                            <p className="text-sm text-gray-600">• "Show sales trends over time"</p>
                            <p className="text-sm text-gray-600">• "What are the key insights?"</p>
                          </div>
                        </div>
                      ) : (
                        chatHistory.map((msg, idx) => (
                          <div
                            key={idx}
                            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                            data-testid={`chat-message-${idx}`}
                          >
                            <div className={`chat-bubble ${msg.role}`}>
                              <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                            </div>
                          </div>
                        ))
                      )}
                      {chatLoading && (
                        <div className="flex justify-start" data-testid="chat-loading">
                          <div className="chat-bubble assistant flex items-center space-x-2">
                            <Loader2 className="h-4 w-4 animate-spin" />
                            <span>Thinking...</span>
                          </div>
                        </div>
                      )}
                      <div ref={chatEndRef} />
                    </div>
                  </ScrollArea>

                  <Separator className="my-4" />

                  {/* Chat Input */}
                  <div className="flex space-x-2" data-testid="chat-input-container">
                    <Input
                      placeholder="Ask a question about your data..."
                      value={chatMessage}
                      onChange={(e) => setChatMessage(e.target.value)}
                      onKeyPress={(e) => e.key === 'Enter' && handleSendMessage()}
                      disabled={chatLoading}
                      data-testid="chat-input"
                    />
                    <Button
                      onClick={handleSendMessage}
                      disabled={chatLoading || !chatMessage.trim()}
                      className="primary-button"
                      data-testid="chat-send-button"
                    >
                      {chatLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Send'}
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ) : (
              <Card className="dashboard-card" data-testid="chat-no-dataset-card">
                <CardContent className="flex flex-col items-center justify-center py-16">
                  <MessageSquare className="h-16 w-16 text-gray-300 mb-4" />
                  <p className="text-lg text-gray-600">No dataset selected</p>
                  <p className="text-sm text-gray-500 mt-2">Upload a file first to chat with your data</p>
                </CardContent>
              </Card>
            )}
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
}

export default App;