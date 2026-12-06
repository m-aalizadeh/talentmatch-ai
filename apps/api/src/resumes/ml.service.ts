import { HttpService } from '@nestjs/axios';
import { Injectable, ServiceUnavailableException } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { Readable } from 'node:stream';
import { firstValueFrom } from 'rxjs';
import FormData from 'form-data';

export interface ExtractedSkill {
  name: string;
  category: string;
}

export interface SkillExtractionResponse {
  skills: ExtractedSkill[];
}

export interface ResumeExtractResult {
  raw_text: string;
  cleaned_text: string;
  character_count: number;
}

@Injectable()
export class MlService {
  private readonly mlServiceUrl: string;

  constructor(
    private readonly httpService: HttpService,
    private readonly configService: ConfigService,
  ) {
    this.mlServiceUrl = this.configService.getOrThrow<string>('ML_SERVICE_URL');
  }

  async extractResume(
    fileBuffer: Buffer,
    fileName: string,
    mimeType: string,
  ): Promise<ResumeExtractResult> {
    const formData = new FormData();

    formData.append('file', Readable.from(fileBuffer), {
      filename: fileName,
      contentType: mimeType,
    });

    try {
      const response = await firstValueFrom(
        this.httpService.post<ResumeExtractResult>(
          `${this.mlServiceUrl}/api/v1/resumes/extract`,
          formData,
          {
            headers: formData.getHeaders(),
            timeout: 30000,
          },
        ),
      );
      return response.data;
    } catch {
      throw new ServiceUnavailableException(
        'Resume extraction service is unavailable',
      );
    }
  }

  async extractSkills(text: string): Promise<ExtractedSkill[]> {
    try {
      const response = await firstValueFrom(
        this.httpService.post<SkillExtractionResponse>(
          `${this.mlServiceUrl}/api/v1/resumes/extract-skills`,
          { text },
          {
            timeout: 30000,
          },
        ),
      );
      return response.data.skills;
    } catch {
      throw new ServiceUnavailableException(
        'Skill extraction service is unavailable',
      );
    }
  }
}
