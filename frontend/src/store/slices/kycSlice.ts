import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import axios from 'axios';

interface KYCApplication {
  id: string;
  user_id: string;
  status: string;
  risk_score?: number;
  confidence_score?: number;
  completion_percentage: number;
  first_name?: string;
  last_name?: string;
  date_of_birth?: string;
  nationality?: string;
  address?: string;
  document_verified: boolean;
  biometric_verified: boolean;
  address_verified: boolean;
  created_at: string;
  updated_at: string;
  approved_at?: string;
}

interface Document {
  id: string;
  type: string;
  status: string;
  quality_score?: number;
  authenticity_score?: number;
}

interface ApplicationGuidance {
  current_step: string;
  next_steps: string[];
  completion_percentage: number;
  estimated_time_remaining: string;
}

interface KYCState {
  applications: KYCApplication[];
  currentApplication: KYCApplication | null;
  guidance: ApplicationGuidance | null;
  documents: Document[];
  isLoading: boolean;
  uploadProgress: number;
  error: string | null;
  realTimeUpdates: any[];
}

const initialState: KYCState = {
  applications: [],
  currentApplication: null,
  guidance: null,
  documents: [],
  isLoading: false,
  uploadProgress: 0,
  error: null,
  realTimeUpdates: [],
};

// API helper with auth token
const getAuthHeaders = () => {
  const token = localStorage.getItem('token');
  return token ? { Authorization: `Bearer ${token}` } : {};
};

// Async thunks
export const createKYCApplication = createAsyncThunk(
  'kyc/createApplication',
  async (applicationData: {
    first_name: string;
    last_name: string;
    date_of_birth: string;
    nationality: string;
    address: string;
  }, { rejectWithValue }) => {
    try {
      const response = await axios.post('/api/kyc/applications', applicationData, {
        headers: getAuthHeaders(),
      });
      return response.data;
    } catch (error: any) {
      return rejectWithValue(error.response.data.detail || 'Failed to create KYC application');
    }
  }
);

export const fetchKYCApplications = createAsyncThunk(
  'kyc/fetchApplications',
  async (_, { rejectWithValue }) => {
    try {
      const response = await axios.get('/api/kyc/applications', {
        headers: getAuthHeaders(),
      });
      return response.data;
    } catch (error: any) {
      return rejectWithValue(error.response.data.detail || 'Failed to fetch applications');
    }
  }
);

export const fetchKYCApplication = createAsyncThunk(
  'kyc/fetchApplication',
  async (applicationId: string, { rejectWithValue }) => {
    try {
      const response = await axios.get(`/api/kyc/applications/${applicationId}`, {
        headers: getAuthHeaders(),
      });
      return response.data;
    } catch (error: any) {
      return rejectWithValue(error.response.data.detail || 'Failed to fetch application');
    }
  }
);

export const uploadDocument = createAsyncThunk(
  'kyc/uploadDocument',
  async (
    { applicationId, documentType, file }: {
      applicationId: string;
      documentType: string;
      file: File;
    },
    { rejectWithValue, dispatch }
  ) => {
    try {
      const formData = new FormData();
      formData.append('document_type', documentType);
      formData.append('file', file);

      const response = await axios.post(
        `/api/kyc/applications/${applicationId}/documents/upload`,
        formData,
        {
          headers: {
            ...getAuthHeaders(),
            'Content-Type': 'multipart/form-data',
          },
          onUploadProgress: (progressEvent) => {
            const progress = Math.round(
              (progressEvent.loaded * 100) / (progressEvent.total || 1)
            );
            dispatch(setUploadProgress(progress));
          },
        }
      );
      return response.data;
    } catch (error: any) {
      return rejectWithValue(error.response.data.detail || 'Document upload failed');
    }
  }
);

export const uploadSelfie = createAsyncThunk(
  'kyc/uploadSelfie',
  async (
    { applicationId, file }: { applicationId: string; file: File },
    { rejectWithValue }
  ) => {
    try {
      const formData = new FormData();
      formData.append('file', file);

      const response = await axios.post(
        `/api/kyc/applications/${applicationId}/selfie/upload`,
        formData,
        {
          headers: {
            ...getAuthHeaders(),
            'Content-Type': 'multipart/form-data',
          },
        }
      );
      return response.data;
    } catch (error: any) {
      return rejectWithValue(error.response.data.detail || 'Selfie upload failed');
    }
  }
);

export const fetchApplicationStatus = createAsyncThunk(
  'kyc/fetchStatus',
  async (applicationId: string, { rejectWithValue }) => {
    try {
      const response = await axios.get(`/api/kyc/applications/${applicationId}/status`, {
        headers: getAuthHeaders(),
      });
      return response.data;
    } catch (error: any) {
      return rejectWithValue(error.response.data.detail || 'Failed to fetch status');
    }
  }
);

export const assessRisk = createAsyncThunk(
  'kyc/assessRisk',
  async (applicationId: string, { rejectWithValue }) => {
    try {
      const response = await axios.post(
        `/api/kyc/applications/${applicationId}/assess-risk`,
        {},
        {
          headers: getAuthHeaders(),
        }
      );
      return response.data;
    } catch (error: any) {
      return rejectWithValue(error.response.data.detail || 'Risk assessment failed');
    }
  }
);

const kycSlice = createSlice({
  name: 'kyc',
  initialState,
  reducers: {
    clearError: (state) => {
      state.error = null;
    },
    setUploadProgress: (state, action: PayloadAction<number>) => {
      state.uploadProgress = action.payload;
    },
    resetUploadProgress: (state) => {
      state.uploadProgress = 0;
    },
    addRealTimeUpdate: (state, action: PayloadAction<any>) => {
      state.realTimeUpdates.push(action.payload);
    },
    clearRealTimeUpdates: (state) => {
      state.realTimeUpdates = [];
    },
    setCurrentApplication: (state, action: PayloadAction<KYCApplication>) => {
      state.currentApplication = action.payload;
    },
    updateApplicationStatus: (state, action: PayloadAction<{ id: string; status: string; completion_percentage?: number }>) => {
      const { id, status, completion_percentage } = action.payload;

      // Update in applications array
      const appIndex = state.applications.findIndex(app => app.id === id);
      if (appIndex !== -1) {
        state.applications[appIndex].status = status;
        if (completion_percentage !== undefined) {
          state.applications[appIndex].completion_percentage = completion_percentage;
        }
      }

      // Update current application if it matches
      if (state.currentApplication && state.currentApplication.id === id) {
        state.currentApplication.status = status;
        if (completion_percentage !== undefined) {
          state.currentApplication.completion_percentage = completion_percentage;
        }
      }
    },
  },
  extraReducers: (builder) => {
    builder
      // Create KYC Application
      .addCase(createKYCApplication.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(createKYCApplication.fulfilled, (state, action) => {
        state.isLoading = false;
        state.currentApplication = action.payload;
        state.applications.unshift(action.payload);
      })
      .addCase(createKYCApplication.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Fetch KYC Applications
      .addCase(fetchKYCApplications.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(fetchKYCApplications.fulfilled, (state, action) => {
        state.isLoading = false;
        state.applications = action.payload;
      })
      .addCase(fetchKYCApplications.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Fetch KYC Application
      .addCase(fetchKYCApplication.fulfilled, (state, action) => {
        state.currentApplication = action.payload;
      })
      // Upload Document
      .addCase(uploadDocument.pending, (state) => {
        state.isLoading = true;
        state.error = null;
        state.uploadProgress = 0;
      })
      .addCase(uploadDocument.fulfilled, (state, action) => {
        state.isLoading = false;
        state.uploadProgress = 100;
      })
      .addCase(uploadDocument.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
        state.uploadProgress = 0;
      })
      // Upload Selfie
      .addCase(uploadSelfie.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(uploadSelfie.fulfilled, (state, action) => {
        state.isLoading = false;
      })
      .addCase(uploadSelfie.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      })
      // Fetch Application Status
      .addCase(fetchApplicationStatus.fulfilled, (state, action) => {
        const status = action.payload;
        state.documents = status.documents || [];

        // Update current application with latest status
        if (state.currentApplication) {
          state.currentApplication.status = status.status;
          state.currentApplication.completion_percentage = status.completion_percentage;
          state.currentApplication.risk_score = status.risk_score;
        }
      })
      // Assess Risk
      .addCase(assessRisk.pending, (state) => {
        state.isLoading = true;
        state.error = null;
      })
      .addCase(assessRisk.fulfilled, (state, action) => {
        state.isLoading = false;
      })
      .addCase(assessRisk.rejected, (state, action) => {
        state.isLoading = false;
        state.error = action.payload as string;
      });
  },
});

export const {
  clearError,
  setUploadProgress,
  resetUploadProgress,
  addRealTimeUpdate,
  clearRealTimeUpdates,
  setCurrentApplication,
  updateApplicationStatus,
} = kycSlice.actions;

export default kycSlice.reducer;