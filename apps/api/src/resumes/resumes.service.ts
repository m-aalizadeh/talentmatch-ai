import {
  BadRequestException,
  Injectable,
  InternalServerErrorException,
  NotFoundException,
} from '@nestjs/common';
import { PrismaService } from '../prisma/prisma.service';
import { extname } from 'node:path';
import { readFile, unlink } from 'node:fs/promises';
import { validateResumeFile } from './utils/file-validator';
import { StorageService } from '../storage/storage.service';
import { randomUUID } from 'node:crypto';
import { MlService } from './ml.service';

@Injectable()
export class ResumesService {
  constructor(
    private readonly prisma: PrismaService,
    private readonly storage: StorageService,
    private readonly mlService: MlService,
  ) {}

  async upload(file: Express.Multer.File, userId: string) {
    if (!file) {
      throw new BadRequestException('File is Required!');
    }

    let objectKey: string | undefined;
    let objectUploaded = false;
    let resumeId: string | undefined;

    try {
      const detectedMimeType = await validateResumeFile(file.path);
      const fileBuffer = await readFile(file.path);
      const extention = extname(file.originalname).toLowerCase();
      objectKey = `${userId}/${randomUUID()}${extention}`;

      await this.storage.upload(objectKey, fileBuffer, detectedMimeType);

      objectUploaded = true;

      const resume = await this.prisma.resume.create({
        data: {
          fileName: file.originalname,
          objectKey,
          bucket: this.storage.getBucket(),
          mimeType: detectedMimeType,
          fileSize: file.size,
          userId,
          status: 'PROCESSING',
        },
      });

      resumeId = resume.id;
      try {
        const extractionResult = await this.mlService.extractResume(
          fileBuffer,
          file.originalname,
          detectedMimeType,
        );

        const processedResume = await this.prisma.resume.update({
          where: { id: resumeId },
          data: {
            rawText: extractionResult.raw_text,
            cleanedText: extractionResult.cleaned_text,
            characterCount: extractionResult.character_count,
            status: 'PROCESSED',
          },
        });
        return {
          message: 'Resume uploaded successfully!',
          processedResume,
        };
      } catch (error) {
        await this.prisma.resume.update({
          where: { id: resumeId },
          data: { status: 'FAILED' },
        });
        throw error;
      }
    } catch (error) {
      if (objectUploaded && objectKey && !resumeId) {
        await this.storage.delete(objectKey).catch(() => undefined);
      }

      throw error;
    } finally {
      await unlink(file.path).catch(() => undefined);
    }
  }

  async getDownloadUrl(resumeId: string, userId: string) {
    const resume = await this.prisma.resume.findFirst({
      where: { id: resumeId, userId },
    });

    if (!resume) {
      throw new NotFoundException('Resume not found');
    }

    const downloadUrl = await this.storage.getDownloadUrl(
      resume.objectKey,
      300,
    );

    return {
      downloadUrl,
      expiresIn: 300,
    };
  }

  async delete(resumeId: string, userId: string) {
    const resume = await this.prisma.resume.findFirst({
      where: { id: resumeId, userId },
    });

    if (!resume) {
      throw new NotFoundException('Resume not found');
    }

    const isDeleted = await this.storage.delete(resume.objectKey);

    if (!isDeleted) {
      throw new InternalServerErrorException(
        'Could not delete resume from storage',
      );
    }

    await this.prisma.resume.delete({
      where: { id: resume.id },
    });
    return {
      message: 'Resume deleted successfully!',
    };
  }

  async getAll(userId: string, page = 1, limit = 10) {
    const skip = (page - 1) * 10;

    const [resumes, total] = await this.prisma.$transaction([
      this.prisma.resume.findMany({
        where: { userId },
        select: {
          id: true,
          fileName: true,
          mimeType: true,
          fileSize: true,
          status: true,
          createdAt: true,
        },
        orderBy: {
          createdAt: 'desc',
        },
        skip,
        take: limit,
      }),
      this.prisma.resume.count({ where: { userId } }),
    ]);

    return {
      data: resumes,
      meta: {
        total,
        page,
        limit,
        totalPages: Math.ceil(total / limit),
      },
    };
  }

  async retry(resumeId: string, userId: string) {
    const resume = await this.prisma.resume.findFirst({
      where: { id: resumeId, userId },
    });

    if (!resume) {
      throw new NotFoundException('Resume not found!');
    }

    if (resume.status !== 'FAILED') {
      throw new BadRequestException('Only failed resumes can be retried!');
    }

    await this.prisma.resume.update({
      where: { id: resumeId },
      data: {
        status: 'PROCESSING',
      },
    });

    try {
      const fileBuffer = await this.storage.download(resume.objectKey);

      const extractionResult = await this.mlService.extractResume(
        fileBuffer,
        resume.fileName,
        resume.mimeType,
      );

      const processedResume = await this.prisma.resume.update({
        where: { id: resume.id },
        data: {
          rawText: extractionResult.raw_text,
          cleanedText: extractionResult.cleaned_text,
          characterCount: extractionResult.character_count,
          status: 'PROCESSED',
        },
      });

      return {
        message: 'Resume processed successfully!',
        resume: processedResume,
      };
    } catch (error) {
      await this.prisma.resume.update({
        where: { id: resumeId },
        data: {
          status: 'FAILED',
        },
      });

      throw error;
    }
  }

  async analyze(resumeId: string, userId: string) {
    const resume = await this.prisma.resume.findFirst({
      where: { id: resumeId, userId },
    });
    if (!resume) {
      throw new NotFoundException('Resume not found!');
    }

    if (resume.status !== 'PROCESSED') {
      throw new BadRequestException('Resume must be processed before analysis');
    }

    if (!resume.cleanedText?.trim()) {
      throw new BadRequestException(
        'Resume does not have any extractable text',
      );
    }

    const skills = await this.mlService.extractSkills(resume.cleanedText);
    return {
      resumeId: resume.id,
      fileName: resume.fileName,
      totalSkills: skills.length,
      skills,
    };
  }
}
