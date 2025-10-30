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
import { Upload, Link, BarChart3, MessageSquare, Loader2, FileSpreadsheet, TrendingUp, Database, ChevronLeft } from 'lucide-react';
import { BarChart, Bar, LineChart, Line, PieChart, Pie, Cell, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const COLORS = ['#667eea', '#764ba2', '#f093fb', '#4facfe', '#43e97b', '#fa709a'];

const generateDynamicSuggestions = (columnsInfo) => {
  if (!columnsInfo) return [];
  
  const categoricalCols = columnsInfo.filter(col => col.data_type === 'categorical' && 
    !col.name.toLowerCase().includes('id') && !col.name.toLowerCase().includes('order'));
  const numericCols = columnsInfo.filter(col => col.data_type === 'numeric' && 
    !col.name.toLowerCase().includes('id'));
  
  const suggestions = [];
  
  if (categoricalCols.length > 0) {
    const primaryCat = categoricalCols[0].name;
    suggestions.push(`• 'What is the most common ${primaryCat.toLowerCase()}?'`);
    suggestions.push(`• 'Show me ${primaryCat.toLowerCase()} breakdown'`);
  }
  
  if (numericCols.length > 0) {
    const primaryNum = numericCols[0].name;
    suggestions.push(`• 'What are the ${primaryNum.toLowerCase()} statistics?'`);
  }
  
  if (categoricalCols.length > 1) {
    suggestions.push(`• 'Compare ${categoricalCols[0].name.toLowerCase()} by ${categoricalCols[1].name.toLowerCase()}'`);
  }
  
  suggestions.push("• 'Summarize the key trends'");
  suggestions.push("• 'What insights can you find?'");
  
  return suggestions.slice(0, 4);
};

function App() {
  const [activeTab, setActiveTab] = useState('excel-upload');
  const [uploading, setUploading] = useState(false);
  const [datasets, setDatasets] = useState([]);
  const [selectedDataset, setSelectedDataset] = useState(null);
  const [googleSheetUrl, setGoogleSheetUrl] = useState('');
  const [chatMessage, setChatMessage] = useState('');
  const [chatHistory, setChatHistory] = useState([]);
  const [chatLoading, setChatLoading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [showChatSplit, setShowChatSplit] = useState(false);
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
    } catch (error) {
      console.error('Error fetching datasets:', error);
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
      setChatHistory(prev => [...prev, { 
        role: 'assistant', 
        content: response.data.response,
        chart_data: response.data.chart_data 
      }]);
    } catch (error) {
      console.error('Error sending message:', error);
      toast.error('Failed to get response');
    } finally {
      setChatLoading(false);
    }
  };

  const prepareChartData = () => {
    if (!selectedDataset || !selectedDataset.data_preview) return null;

    const { data_preview, columns_info, summary_stats } = selectedDataset;
    const numericCols = columns_info.filter(col => col.data_type === 'numeric');
    const categoricalCols = columns_info.filter(col => col.data_type === 'categorical');

    // Universal priority keywords for any dataset type
    const UNIVERSAL_PRIORITY_KEYWORDS = [
      // Academic/Education
      'grade', 'class', 'level', 'department', 'major', 'course', 'subject', 'semester',
      // Business/E-commerce  
      'category', 'type', 'method', 'status', 'product', 'payment', 'device',
      // General
      'gender', 'region', 'city', 'state', 'country', 'rating', 'priority', 'group'
    ];
    
    const EXCLUDE_KEYWORDS = ['id', 'order', 'customer', 'code', 'sku', 'transaction'];

    // Find multiple relevant categorical columns for charts
    const findBusinessCategoricalColumns = () => {
      const results = [];
      
      // First: find priority columns based on universal keywords
      for (const keyword of UNIVERSAL_PRIORITY_KEYWORDS) {
        const match = categoricalCols.find(col => 
          col.name.toLowerCase().includes(keyword) && 
          !EXCLUDE_KEYWORDS.some(excl => col.name.toLowerCase().includes(excl))
        );
        if (match && !results.includes(match)) {
          results.push(match);
          if (results.length >= 3) break;
        }
      }
      
      // If we need more, add any non-ID columns
      if (results.length < 3) {
        for (const col of categoricalCols) {
          if (!EXCLUDE_KEYWORDS.some(excl => col.name.toLowerCase().includes(excl)) && !results.includes(col)) {
            results.push(col);
            if (results.length >= 3) break;
          }
        }
      }
      
      return results;
    };

    const businessCols = findBusinessCategoricalColumns();
    
    // Chart 1: Primary categorical distribution (use full dataset stats)
    const barData = [];
    if (businessCols[0] && summary_stats?.categorical_summary) {
      const catName = businessCols[0].name;
      const catSummary = summary_stats.categorical_summary[catName];
      
      if (catSummary) {
        const sorted = Object.entries(catSummary)
          .sort((a, b) => b[1] - a[1])
          .slice(0, 10);
        
        sorted.forEach(([key, value]) => {
          barData.push({ name: String(key), value: value });
        });
      }
    }

    // Chart 2: Secondary categorical distribution
    const pieData = [];
    if (businessCols[1] && summary_stats?.categorical_summary) {
      const catName = businessCols[1].name;
      const catSummary = summary_stats.categorical_summary[catName];
      
      if (catSummary) {
        const sorted = Object.entries(catSummary)
          .sort((a, b) => b[1] - a[1])
          .slice(0, 6);
        
        sorted.forEach(([key, value]) => {
          pieData.push({ name: String(key), value: value });
        });
      }
    }

    // Chart 3: Numeric distribution (histogram-style)
    const histogramData = [];
    if (numericCols.length > 0 && data_preview.length > 0) {
      // Find most relevant numeric column for any dataset type
      const NUMERIC_PRIORITY = [
        // Academic
        'score', 'grade', 'gpa', 'points', 'marks',
        // Business
        'price', 'amount', 'revenue', 'sales', 'total', 'quantity',
        // General
        'rating', 'value', 'count', 'number', 'age', 'duration'
      ];
      let numCol = numericCols.find(col => 
        NUMERIC_PRIORITY.some(kw => col.name.toLowerCase().includes(kw))
      );
      
      if (!numCol) numCol = numericCols[0];
      
      // Create bins for histogram
      const values = data_preview.map(row => parseFloat(row[numCol.name])).filter(v => !isNaN(v));
      const min = Math.min(...values);
      const max = Math.max(...values);
      const binCount = 10;
      const binSize = (max - min) / binCount;
      
      const bins = Array(binCount).fill(0);
      values.forEach(val => {
        const binIndex = Math.min(Math.floor((val - min) / binSize), binCount - 1);
        bins[binIndex]++;
      });
      
      bins.forEach((count, idx) => {
        const binStart = (min + idx * binSize).toFixed(0);
        const binEnd = (min + (idx + 1) * binSize).toFixed(0);
        histogramData.push({
          range: `${binStart}-${binEnd}`,
          count: count,
          numericCol: numCol.name
        });
      });
    }

    return { 
      barData, 
      pieData, 
      histogramData,
      numericCols, 
      categoricalCols,
      bestCatCol: businessCols[0]?.name || 'Primary Category',
      secondCatCol: businessCols[1]?.name || 'Secondary Category',
      businessCols
    };
  };

  const chartData = prepareChartData();

  const renderDashboard = () => (
    <div className="space-y-6">
      {/* Dataset Header */}
      <Card className="dashboard-card" data-testid="dataset-header-card">
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle className="text-2xl" data-testid="dataset-name">{selectedDataset.name}</CardTitle>
              <CardDescription data-testid="dataset-meta">
                Uploaded on {new Date(selectedDataset.upload_date).toLocaleDateString()} • {selectedDataset.row_count} rows • {selectedDataset.columns_info.length} columns
              </CardDescription>
            </div>
            <Button 
              onClick={() => setShowChatSplit(true)} 
              variant="outline"
              data-testid="open-chat-button"
            >
              <MessageSquare className="h-4 w-4 mr-2" />
              Chat with Data
            </Button>
          </div>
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
          {/* Bar Chart - Primary Category */}
          {chartData.barData.length > 0 && (
            <Card className="dashboard-card" data-testid="bar-chart-card">
              <CardHeader>
                <CardTitle>{chartData.bestCatCol} Distribution</CardTitle>
                <CardDescription>Frequency distribution of {chartData.bestCatCol.toLowerCase()} values</CardDescription>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={chartData.barData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" angle={-45} textAnchor="end" height={100} />
                    <YAxis label={{ value: 'Count', angle: -90, position: 'insideLeft' }} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#667eea" name="Count" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          )}

          {/* Pie Chart - Secondary Category */}
          {chartData.pieData.length > 0 && (
            <Card className="dashboard-card" data-testid="pie-chart-card">
              <CardHeader>
                <CardTitle>{chartData.secondCatCol} Distribution</CardTitle>
                <CardDescription>Proportion breakdown</CardDescription>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={300}>
                  <PieChart>
                    <Pie
                      data={chartData.pieData}
                      cx="50%"
                      cy="50%"
                      labelLine={false}
                      label={(entry) => `${entry.name} (${entry.value})`}
                      outerRadius={80}
                      fill="#8884d8"
                      dataKey="value"
                    >
                      {chartData.pieData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          )}

          {/* Histogram - Numeric Distribution */}
          {chartData.histogramData && chartData.histogramData.length > 0 && (
            <Card className="dashboard-card" data-testid="histogram-chart-card">
              <CardHeader>
                <CardTitle>{chartData.histogramData[0]?.numericCol || 'Value'} Distribution</CardTitle>
                <CardDescription>Frequency distribution across ranges</CardDescription>
              </CardHeader>
              <CardContent>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={chartData.histogramData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="range" angle={-45} textAnchor="end" height={80} />
                    <YAxis label={{ value: 'Frequency', angle: -90, position: 'insideLeft' }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#764ba2" name="Frequency" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          )}
        </div>
      )}
    </div>
  );

  const renderChat = () => (
    <div className="space-y-4">
      <ScrollArea className="h-[400px] w-full pr-4" data-testid="chat-history">
        <div className="space-y-4">
          {chatHistory.length === 0 ? (
            <div className="text-center py-12" data-testid="chat-empty-state">
              <MessageSquare className="h-12 w-12 text-gray-300 mx-auto mb-4" />
              <p className="text-gray-600 font-medium">Start a conversation!</p>
              <p className="text-sm text-gray-500 mt-2">Try asking:</p>
              <div className="mt-4 space-y-2">
                {selectedDataset && selectedDataset.columns_info ? (
                  generateDynamicSuggestions(selectedDataset.columns_info).map((suggestion, idx) => (
                    <p key={idx} className="text-sm text-gray-600 cursor-pointer hover:text-purple-600" 
                       onClick={() => setChatMessage(suggestion.replace('• ', '').replace(/'/g, ''))}>
                      {suggestion}
                    </p>
                  ))
                ) : (
                  <>
                    <p className="text-sm text-gray-600">• "What's the summary of this data?"</p>
                    <p className="text-sm text-gray-600">• "Show me key insights"</p>
                    <p className="text-sm text-gray-600">• "What trends do you see?"</p>
                  </>
                )}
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
                  {msg.chart_data && (
                    <div className="mt-4 p-4 bg-white rounded-lg border">
                      <h4 className="text-sm font-medium mb-3">{msg.chart_data.title}</h4>
                      <ResponsiveContainer width="100%" height={200}>
                        {msg.chart_data.chart_type === 'bar' || msg.chart_data.chart_type === 'histogram' ? (
                          <BarChart data={msg.chart_data.data}>
                            <CartesianGrid strokeDasharray="3 3" />
                            <XAxis dataKey="name" angle={-45} textAnchor="end" height={60} />
                            <YAxis />
                            <Tooltip />
                            <Bar dataKey="value" fill="#667eea" />
                          </BarChart>
                        ) : msg.chart_data.chart_type === 'pie' ? (
                          <PieChart>
                            <Pie
                              data={msg.chart_data.data}
                              cx="50%"
                              cy="50%"
                              outerRadius={60}
                              fill="#8884d8"
                              dataKey="value"
                              label={(entry) => `${entry.name} (${entry.value})`}
                            >
                              {msg.chart_data.data.map((entry, index) => (
                                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                              ))}
                            </Pie>
                            <Tooltip />
                          </PieChart>
                        ) : null}
                      </ResponsiveContainer>
                    </div>
                  )}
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
    </div>
  );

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
              {selectedDataset && (
                <Button 
                  variant="outline" 
                  size="sm"
                  onClick={() => {
                    setSelectedDataset(null);
                    setActiveTab('excel-upload');
                    setChatHistory([]);
                    setShowChatSplit(false);
                  }}
                  data-testid="new-upload-button"
                >
                  <Upload className="h-4 w-4 mr-2" />
                  New Upload
                </Button>
              )}
              <span className="text-sm text-gray-600" data-testid="dataset-count">{datasets.length} Datasets</span>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {!selectedDataset ? (
          /* Upload Section */
          <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
            <TabsList className="grid w-full grid-cols-2 lg:w-[500px]" data-testid="upload-tabs">
              <TabsTrigger value="excel-upload" className="space-x-2" data-testid="excel-upload-tab">
                <FileSpreadsheet className="h-4 w-4" />
                <span>Excel / CSV Upload</span>
              </TabsTrigger>
              <TabsTrigger value="google-sheets" className="space-x-2" data-testid="google-sheets-tab">
                <Link className="h-4 w-4" />
                <span>Google Sheets</span>
              </TabsTrigger>
            </TabsList>

            {/* Excel Upload Tab */}
            <TabsContent value="excel-upload">
              <Card className="dashboard-card" data-testid="file-upload-card">
                <CardHeader>
                  <CardTitle className="flex items-center space-x-2">
                    <FileSpreadsheet className="h-5 w-5" />
                    <span>Upload Excel or CSV File</span>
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
            </TabsContent>

            {/* Google Sheets Tab */}
            <TabsContent value="google-sheets">
              <Card className="dashboard-card" data-testid="google-sheets-card">
                <CardHeader>
                  <CardTitle className="flex items-center space-x-2">
                    <Link className="h-5 w-5" />
                    <span>Import from Google Sheets</span>
                  </CardTitle>
                  <CardDescription>Paste a public Google Sheets link to analyze your data</CardDescription>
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
                    <p className="text-xs text-gray-500">⚠️ Make sure the sheet is publicly accessible</p>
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
                      <>
                        <Link className="h-4 w-4 mr-2" />
                        Process Google Sheet
                      </>
                    )}
                  </Button>
                </CardContent>
              </Card>
            </TabsContent>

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
          </Tabs>
        ) : showChatSplit ? (
          /* Split View: Dashboard + Chat */
          <div className="space-y-4">
            <Button 
              variant="outline" 
              onClick={() => setShowChatSplit(false)}
              data-testid="close-chat-button"
            >
              <ChevronLeft className="h-4 w-4 mr-2" />
              Back to Dashboard
            </Button>
            <div className="grid lg:grid-cols-2 gap-6">
              {/* Left: Dashboard Summary */}
              <div className="space-y-4">
                <Card className="dashboard-card">
                  <CardHeader>
                    <CardTitle className="text-lg">{selectedDataset.name}</CardTitle>
                    <CardDescription>{selectedDataset.row_count} rows • {selectedDataset.columns_info.length} columns</CardDescription>
                  </CardHeader>
                </Card>
                
                {/* Key Stats */}
                <div className="grid grid-cols-2 gap-4">
                  <Card className="stat-card">
                    <div className="text-center">
                      <p className="text-sm opacity-90">Rows</p>
                      <p className="text-2xl font-bold mt-1">{selectedDataset.row_count}</p>
                    </div>
                  </Card>
                  <Card className="stat-card">
                    <div className="text-center">
                      <p className="text-sm opacity-90">Columns</p>
                      <p className="text-2xl font-bold mt-1">{selectedDataset.columns_info.length}</p>
                    </div>
                  </Card>
                </div>

                {/* Small Chart Preview */}
                {chartData && chartData.barData.length > 0 && (
                  <Card className="dashboard-card">
                    <CardHeader>
                      <CardTitle className="text-base">Data Preview</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <ResponsiveContainer width="100%" height={200}>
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
              </div>

              {/* Right: Chat */}
              <Card className="dashboard-card" data-testid="chat-interface-card">
                <CardHeader>
                  <CardTitle>Chat with Your Data</CardTitle>
                  <CardDescription>Ask questions and get AI-powered insights</CardDescription>
                </CardHeader>
                <CardContent>
                  {renderChat()}
                </CardContent>
              </Card>
            </div>
          </div>
        ) : (
          /* Full Dashboard View */
          renderDashboard()
        )}
      </main>
    </div>
  );
}

export default App;